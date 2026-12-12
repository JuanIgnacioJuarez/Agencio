"""Señas, presupuestos con seña y forma de pago, y aceptar o rechazar un presupuesto."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import update

from app.core.dinero import FaltaCotizacion, convertir, cubre
from app.db.session import SessionLocal, fijar_agencia
from app.models import Vehiculo
from app.models.enums import Moneda
from tests.conftest import Cuenta, json_vehiculo

# --- Ayudas ----------------------------------------------------------------------------


def alta_vehiculo(cliente, cuenta: Cuenta, **cambios) -> dict:
    datos = json_vehiculo(cuenta.sucursal_id, **cambios)
    respuesta = cliente.post("/vehiculos", headers=cuenta.headers, json=datos)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def alta_cliente(cliente, headers, nombre="Ana") -> dict:
    respuesta = cliente.post(
        "/clientes", headers=headers, json={"nombre": nombre, "apellido": "Pérez"}
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def senar(cliente, headers, vehiculo_id, cliente_id, **datos):
    cuerpo = {
        "vehiculo_id": vehiculo_id,
        "cliente_id": cliente_id,
        "monto": "1000",
        "moneda": "USD",
    }
    return cliente.post("/senas", headers=headers, json={**cuerpo, **datos})


def presupuestar(cliente, headers, vehiculo_id, cliente_id, **datos):
    cuerpo = {"vehiculo_id": vehiculo_id, "cliente_id": cliente_id, **datos}
    return cliente.post("/presupuestos", headers=headers, json=cuerpo)


def estado_vehiculo(cliente, cuenta: Cuenta, vehiculo_id) -> str:
    return cliente.get(f"/vehiculos/{vehiculo_id}", headers=cuenta.headers).json()["estado"]


@pytest.fixture
def auto(cliente, cuenta_a) -> dict:
    """Toyota Corolla de USD 18.500."""
    return alta_vehiculo(cliente, cuenta_a)


@pytest.fixture
def ana(cliente, cuenta_a) -> dict:
    return alta_cliente(cliente, cuenta_a.headers)


@pytest.fixture
def sena(cliente, cuenta_a, auto, ana) -> dict:
    respuesta = senar(cliente, cuenta_a.headers, auto["id"], ana["id"])
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


# --- Señas -----------------------------------------------------------------------------


def test_registrar_una_sena_sena_el_vehiculo(cliente, cuenta_a, auto, sena):
    assert sena["estado"] == "vigente"
    assert sena["vencida"] is False
    vence = date.fromisoformat(sena["fecha"]) + timedelta(days=7)
    assert sena["fecha_vencimiento"] == vence.isoformat()
    assert estado_vehiculo(cliente, cuenta_a, auto["id"]) == "senado"
    # Un vehículo señado sale del catálogo público.
    catalogo = cliente.get("/publico/agencias/autos-maipu/vehiculos").json()
    assert catalogo["vehiculos"] == []


def test_se_puede_senar_uno_en_preparacion(cliente, cuenta_a, ana):
    auto = alta_vehiculo(cliente, cuenta_a)
    cliente.patch(
        f"/vehiculos/{auto['id']}", headers=cuenta_a.headers, json={"estado": "en_preparacion"}
    )
    assert senar(cliente, cuenta_a.headers, auto["id"], ana["id"]).status_code == 201


def test_no_se_sena_dos_veces(cliente, cuenta_a, auto, sena):
    beto = alta_cliente(cliente, cuenta_a.headers, "Beto")
    respuesta = senar(cliente, cuenta_a.headers, auto["id"], beto["id"])
    assert respuesta.status_code == 409


@pytest.mark.parametrize("estado", ["vendido", "retirado"])
def test_no_se_sena_un_vehiculo_vendido_o_retirado(cliente, cuenta_a, auto, ana, estado):
    agencia_id = cliente.get("/auth/yo", headers=cuenta_a.headers).json()["agencia_id"]
    with SessionLocal() as s:
        fijar_agencia(s, agencia_id)
        s.execute(update(Vehiculo).where(Vehiculo.id == auto["id"]).values(estado=estado))
        s.commit()
    assert senar(cliente, cuenta_a.headers, auto["id"], ana["id"]).status_code == 409


@pytest.mark.parametrize(
    "datos", [{"monto": "0"}, {"monto": "-5"}, {"vencimiento_dias": 0}, {"vencimiento_dias": 91}]
)
def test_datos_invalidos_de_una_sena(cliente, cuenta_a, auto, ana, datos):
    assert senar(cliente, cuenta_a.headers, auto["id"], ana["id"], **datos).status_code == 422


def test_el_vendedor_sena_solo_a_sus_clientes_y_ve_solo_sus_senas(
    cliente, cuenta_a, vendedor_a, auto, ana
):
    # Ana es del dueño: para el vendedor no existe.
    assert senar(cliente, vendedor_a, auto["id"], ana["id"]).status_code == 404

    suyo = alta_cliente(cliente, vendedor_a, "Carla")
    otro = alta_vehiculo(cliente, cuenta_a)
    assert senar(cliente, vendedor_a, otro["id"], suyo["id"]).status_code == 201
    assert senar(cliente, cuenta_a.headers, auto["id"], ana["id"]).status_code == 201

    assert len(cliente.get("/senas", headers=vendedor_a).json()) == 1
    assert len(cliente.get("/senas", headers=cuenta_a.headers).json()) == 2


def test_no_se_sena_con_datos_de_otra_agencia(cliente, cuenta_a, cuenta_b, auto, ana):
    de_b = alta_vehiculo(cliente, cuenta_b)
    cliente_b = alta_cliente(cliente, cuenta_b.headers)
    assert senar(cliente, cuenta_a.headers, de_b["id"], ana["id"]).status_code == 404
    assert senar(cliente, cuenta_a.headers, auto["id"], cliente_b["id"]).status_code == 404


def test_una_sena_vencida_se_marca_vencida(cliente, cuenta_a, sena, monkeypatch):
    vence = date.fromisoformat(sena["fecha_vencimiento"])
    url = f"/senas/{sena['id']}"
    monkeypatch.setattr("app.api.senas.hoy", lambda: vence)
    assert cliente.get(url, headers=cuenta_a.headers).json()["vencida"] is False
    monkeypatch.setattr("app.api.senas.hoy", lambda: vence + timedelta(days=1))
    datos = cliente.get(url, headers=cuenta_a.headers).json()
    assert (datos["estado"], datos["vencida"]) == ("vigente", True)


@pytest.mark.parametrize(("accion", "estado"), [("devolver", "devuelta"), ("perder", "perdida")])
def test_cerrar_una_sena_libera_el_vehiculo(cliente, cuenta_a, auto, sena, accion, estado):
    respuesta = cliente.post(f"/senas/{sena['id']}/{accion}", headers=cuenta_a.headers)
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == estado
    assert estado_vehiculo(cliente, cuenta_a, auto["id"]) == "disponible"
    # Ya cerrada, no se vuelve a cerrar.
    otra_vez = cliente.post(f"/senas/{sena['id']}/devolver", headers=cuenta_a.headers)
    assert otra_vez.status_code == 409


def test_el_vendedor_no_cierra_senas_ajenas(cliente, cuenta_a, vendedor_a, cuenta_b, sena):
    for ajeno in (vendedor_a, cuenta_b.headers):
        assert cliente.post(f"/senas/{sena['id']}/devolver", headers=ajeno).status_code == 404


def test_el_vendedor_cierra_sus_senas(cliente, cuenta_a, vendedor_a):
    carla = alta_cliente(cliente, vendedor_a, "Carla")
    auto = alta_vehiculo(cliente, cuenta_a)
    sena = senar(cliente, vendedor_a, auto["id"], carla["id"]).json()
    assert cliente.post(f"/senas/{sena['id']}/perder", headers=vendedor_a).status_code == 200


def test_cerrar_la_sena_da_de_baja_sus_presupuestos(cliente, cuenta_a, auto, ana, sena):
    p = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()
    cliente.post(f"/senas/{sena['id']}/devolver", headers=cuenta_a.headers)
    datos = cliente.get(f"/presupuestos/{p['id']}", headers=cuenta_a.headers).json()
    assert datos["estado"] == "rechazado"


# --- Presupuestos con seña -------------------------------------------------------------


def test_un_senado_solo_se_presupuesta_a_quien_seno(cliente, cuenta_a, auto, ana, sena):
    beto = alta_cliente(cliente, cuenta_a.headers, "Beto")
    respuesta = presupuestar(cliente, cuenta_a.headers, auto["id"], beto["id"])
    assert respuesta.status_code == 409
    assert "señado por otro cliente" in respuesta.json()["detail"]

    p = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()
    assert p["sena"]["id"] == sena["id"]
    assert Decimal(p["saldo"]) == Decimal("17500")  # 18.500 - 1.000
    assert p["pagos"] == []  # sin forma de pago detallada


def test_sena_en_pesos_sobre_un_precio_en_dolares(cliente, cuenta_a, auto, ana):
    senar(cliente, cuenta_a.headers, auto["id"], ana["id"], monto="500000", moneda="ARS")

    sin_cotizacion = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"])
    assert sin_cotizacion.status_code == 422
    assert "cotización" in sin_cotizacion.json()["detail"]

    p = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"], cotizacion_usd="1250").json()
    assert Decimal(p["cotizacion_usd"]) == Decimal("1250")
    assert Decimal(p["saldo"]) == Decimal("18100")  # 500.000 / 1.250 = 400


def test_la_sena_no_puede_superar_el_precio(cliente, cuenta_a, auto, ana):
    senar(cliente, cuenta_a.headers, auto["id"], ana["id"], monto="20000")
    respuesta = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"])
    assert respuesta.status_code == 422


# --- Forma de pago ---------------------------------------------------------------------


def test_lineas_de_pago_que_suman_el_precio(cliente, cuenta_a, auto, ana, sena):
    pagos = [
        {"tipo": "contado", "monto": "10000", "moneda": "USD"},
        {"tipo": "financiado", "monto": "9375000", "moneda": "ARS", "detalle": "12 cuotas"},
    ]
    respuesta = presupuestar(
        cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos, cotizacion_usd="1250"
    )
    assert respuesta.status_code == 201, respuesta.text
    # 10.000 + 7.500 (9.375.000 / 1.250) + 1.000 de seña = 18.500. La seña entra sola.
    lineas = [(p["tipo"], Decimal(p["monto"]), p["moneda"]) for p in respuesta.json()["pagos"]]
    assert lineas == [
        ("contado", Decimal("10000"), "USD"),
        ("financiado", Decimal("9375000"), "ARS"),
        ("sena", Decimal("1000"), "USD"),
    ]


@pytest.mark.parametrize(
    ("pagos", "extra", "mensaje"),
    [
        ([{"tipo": "contado", "monto": "18000", "moneda": "USD"}], {}, "sumar el precio"),
        ([{"tipo": "contado", "monto": "19000", "moneda": "USD"}], {}, "sumar el precio"),
        (
            [{"tipo": "contado", "monto": "18500", "moneda": "ARS"}],
            {},
            "cotización",
        ),
    ],
)
def test_lineas_de_pago_que_no_cierran(cliente, cuenta_a, auto, ana, pagos, extra, mensaje):
    respuesta = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos, **extra)
    assert respuesta.status_code == 422
    assert mensaje in respuesta.json()["detail"]


def test_la_sena_no_se_carga_a_mano(cliente, cuenta_a, auto, ana):
    pagos = [{"tipo": "sena", "monto": "18500", "moneda": "USD"}]
    respuesta = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos)
    assert respuesta.status_code == 422


# --- Aceptar y rechazar ----------------------------------------------------------------


def test_aceptar_y_rechazar(cliente, cuenta_a, auto, ana):
    uno = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()
    otro = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()

    aceptado = cliente.post(f"/presupuestos/{uno['id']}/aceptar", headers=cuenta_a.headers)
    assert aceptado.json()["estado"] == "aceptado"
    rechazado = cliente.post(f"/presupuestos/{otro['id']}/rechazar", headers=cuenta_a.headers)
    assert rechazado.json()["estado"] == "rechazado"

    for p in (uno, otro):  # una respuesta es definitiva
        for accion in ("aceptar", "rechazar"):
            url = f"/presupuestos/{p['id']}/{accion}"
            assert cliente.post(url, headers=cuenta_a.headers).status_code == 409


def test_un_vencido_no_se_acepta_pero_se_rechaza(cliente, cuenta_a, auto, ana, monkeypatch):
    p = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"], validez_dias=3).json()
    vence = date.fromisoformat(p["fecha_vencimiento"])
    monkeypatch.setattr("app.api.presupuestos.hoy", lambda: vence + timedelta(days=1))
    url = f"/presupuestos/{p['id']}"
    assert cliente.post(f"{url}/aceptar", headers=cuenta_a.headers).status_code == 409
    assert cliente.post(f"{url}/rechazar", headers=cuenta_a.headers).status_code == 200


def test_no_se_acepta_si_despues_seno_otro_cliente(cliente, cuenta_a, auto, ana):
    beto = alta_cliente(cliente, cuenta_a.headers, "Beto")
    p = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()
    senar(cliente, cuenta_a.headers, auto["id"], beto["id"])
    url = f"/presupuestos/{p['id']}/aceptar"
    assert cliente.post(url, headers=cuenta_a.headers).status_code == 409


def test_se_acepta_el_presupuesto_con_la_sena(cliente, cuenta_a, auto, ana, sena):
    p = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()
    url = f"/presupuestos/{p['id']}/aceptar"
    assert cliente.post(url, headers=cuenta_a.headers).status_code == 200


def test_el_vendedor_responde_solo_sus_presupuestos(
    cliente, cuenta_a, vendedor_a, cuenta_b, auto, ana
):
    p = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()
    for ajeno in (vendedor_a, cuenta_b.headers):
        url = f"/presupuestos/{p['id']}/aceptar"
        assert cliente.post(url, headers=ajeno).status_code == 404


# --- Link público ----------------------------------------------------------------------


def test_link_de_un_vehiculo_senado_por_otro_cliente(cliente, cuenta_a, auto, ana):
    beto = alta_cliente(cliente, cuenta_a.headers, "Beto")
    p = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()
    senar(cliente, cuenta_a.headers, auto["id"], beto["id"])
    datos = cliente.get(f"/publico/presupuestos/{p['token_publico']}").json()
    assert datos["estado"] == "no_disponible"
    assert datos["presupuesto"] is None


def test_link_con_sena_y_forma_de_pago(cliente, cuenta_a, auto, ana, sena):
    pagos = [{"tipo": "transferencia", "monto": "17500", "moneda": "USD", "detalle": "Galicia"}]
    p = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos).json()
    datos = cliente.get(f"/publico/presupuestos/{p['token_publico']}").json()
    assert datos["estado"] == "vigente"
    detalle = datos["presupuesto"]
    assert Decimal(detalle["sena"]["monto"]) == Decimal("1000")
    assert Decimal(detalle["saldo"]) == Decimal("17500")
    assert [(x["tipo"], x["detalle"]) for x in detalle["pagos"]] == [
        ("transferencia", "Galicia"),
        ("sena", "Seña"),
    ]


# --- Borrado real ----------------------------------------------------------------------


def test_no_se_borra_un_vehiculo_con_senas(cliente, cuenta_a, auto, sena):
    cliente.post(f"/senas/{sena['id']}/devolver", headers=cuenta_a.headers)
    respuesta = cliente.delete(f"/vehiculos/{auto['id']}/definitivo", headers=cuenta_a.headers)
    assert respuesta.status_code == 409
    assert "señas" in respuesta.json()["detail"]


# --- Cuentas con dinero ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("monto", "de", "a", "esperado"),
    [
        ("100", "USD", "ARS", "125000.00"),
        ("500000", "ARS", "USD", "400.00"),
        ("1000", "ARS", "USD", "0.80"),
        ("1", "ARS", "USD", "0.00"),  # medio centavo de dólar se redondea
        ("18500", "USD", "USD", "18500"),
    ],
)
def test_convertir(monto, de, a, esperado):
    resultado = convertir(Decimal(monto), Moneda(de), Moneda(a), Decimal("1250"))
    assert resultado == Decimal(esperado)


def test_convertir_sin_cotizacion():
    with pytest.raises(FaltaCotizacion):
        convertir(Decimal("1"), Moneda.USD, Moneda.ARS, None)


def test_cubre_tolera_un_centavo_por_linea_convertida():
    cot = Decimal("1300")
    # 1.000 ARS = 0,769... USD -> 0,77. Tres líneas: 2,31 USD contra 2,30 de precio.
    tres = [(Decimal("1000"), Moneda.ARS)] * 3
    assert cubre(tres, Decimal("2.30"), Moneda.USD, cot)
    assert not cubre(tres, Decimal("2.27"), Moneda.USD, cot)
    # Sin conversión no hay tolerancia.
    assert not cubre([(Decimal("2.31"), Moneda.USD)], Decimal("2.30"), Moneda.USD, cot)
