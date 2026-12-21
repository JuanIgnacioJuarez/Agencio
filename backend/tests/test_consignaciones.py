"""Consignaciones: acuerdo, cambios, venta con permuta, liquidación y retiro."""

from datetime import timedelta
from decimal import Decimal

import pytest

from app.core.fechas import hoy
from tests.test_asistente import _ventas_por_el_asistente
from tests.test_senas_y_presupuestos import (
    alta_cliente,
    alta_vehiculo,
    estado_vehiculo,
    presupuestar,
    senar,
)
from tests.test_ventas import permuta, vender

# --- Ayudas ----------------------------------------------------------------------------

PORCENTAJE = {"tipo_acuerdo": "porcentaje", "valor_acuerdo": "10"}
CONTADO = [{"tipo": "contado", "monto": "10000", "moneda": "USD"}]


def consignar(cliente, headers, vehiculo_id, consignante_id, acuerdo=PORCENTAJE, **datos):
    cuerpo = {"vehiculo_id": vehiculo_id, "consignante_id": consignante_id, **acuerdo, **datos}
    return cliente.post("/consignaciones", headers=headers, json=cuerpo)


def ver(cliente, headers, consignacion_id) -> dict:
    return cliente.get(f"/consignaciones/{consignacion_id}", headers=headers).json()


def tipos_no_leidos(cliente, headers) -> list[str]:
    avisos = cliente.get("/notificaciones", headers=headers, params={"solo_no_leidas": True})
    return [a["tipo"] for a in avisos.json()]


@pytest.fixture
def consignante(cliente, cuenta_a) -> dict:
    return alta_cliente(cliente, cuenta_a.headers, "Marta")


@pytest.fixture
def ana(cliente, cuenta_a) -> dict:
    return alta_cliente(cliente, cuenta_a.headers, "Ana")


@pytest.fixture
def consignado(cliente, cuenta_a) -> dict:
    """Un Corolla en consignación, de USD 10.000, sin acuerdo todavía."""
    return alta_vehiculo(cliente, cuenta_a, origen="consignacion", precio="10000")


@pytest.fixture
def acuerdo(cliente, cuenta_a, consignado, consignante) -> dict:
    respuesta = consignar(cliente, cuenta_a.headers, consignado["id"], consignante["id"])
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


# --- Acuerdo ---------------------------------------------------------------------------


def test_sin_acuerdo_se_avisa_al_dueno_y_no_se_vende(cliente, cuenta_a, vendedor_a, consignante):
    auto = alta_vehiculo(cliente, cuenta_a, origen="consignacion", precio="10000")
    assert tipos_no_leidos(cliente, cuenta_a.headers) == ["acuerdo_pendiente"]
    ana = alta_cliente(cliente, cuenta_a.headers)
    respuesta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=CONTADO)
    assert respuesta.status_code == 409
    assert "sin acuerdo" in respuesta.json()["detail"]
    # Señar y presupuestar sí se puede.
    assert presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"]).status_code == 201

    consignar(cliente, cuenta_a.headers, auto["id"], consignante["id"])
    assert tipos_no_leidos(cliente, cuenta_a.headers) == []
    assert vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=CONTADO).status_code == (
        201
    )


def test_el_acuerdo_es_solo_del_dueno(cliente, vendedor_a, consignado, consignante, acuerdo):
    assert cliente.get("/consignaciones", headers=vendedor_a).status_code == 403
    url = f"/consignaciones/{acuerdo['id']}"
    assert cliente.get(url, headers=vendedor_a).status_code == 403
    # Pero ve que el vehículo está en consignación y su precio.
    vehiculo = cliente.get(f"/vehiculos/{consignado['id']}", headers=vendedor_a).json()
    assert (vehiculo["origen"], vehiculo["precio"]) == ("consignacion", "10000.00")


def test_alta_del_acuerdo(acuerdo, consignado, consignante):
    assert (acuerdo["estado"], acuerdo["liquidado"]) == ("vigente", False)
    assert acuerdo["fecha_inicio"] == hoy().isoformat()
    assert (acuerdo["vehiculo_id"], acuerdo["consignante_id"]) == (
        consignado["id"],
        consignante["id"],
    )
    assert acuerdo["consignante_nombre"] == "Marta Pérez"
    assert acuerdo["vehiculo_nombre"] == "Toyota Corolla 2019"


def test_la_lista_trae_los_nombres_y_el_stock_los_que_no_tienen_acuerdo(
    cliente, cuenta_a, consignado, consignante
):
    otro = alta_vehiculo(cliente, cuenta_a, origen="consignacion", precio="5000")
    alta_vehiculo(cliente, cuenta_a)  # propio: no necesita acuerdo
    consignar(cliente, cuenta_a.headers, consignado["id"], consignante["id"])

    lista = cliente.get("/consignaciones", headers=cuenta_a.headers).json()
    assert [c["consignante_nombre"] for c in lista] == ["Marta Pérez"]
    sin_acuerdo = cliente.get(
        "/vehiculos", headers=cuenta_a.headers, params={"sin_acuerdo": True}
    ).json()
    assert [v["id"] for v in sin_acuerdo] == [otro["id"]]
    consignados = cliente.get(
        "/vehiculos", headers=cuenta_a.headers, params={"origen": "consignacion"}
    ).json()
    assert {v["id"] for v in consignados} == {otro["id"], consignado["id"]}


@pytest.mark.parametrize(
    "acuerdo",
    [
        {"tipo_acuerdo": "porcentaje", "valor_acuerdo": "10", "moneda": "USD"},
        {"tipo_acuerdo": "porcentaje", "valor_acuerdo": "100"},
        {"tipo_acuerdo": "monto_fijo", "valor_acuerdo": "800"},
        {"tipo_acuerdo": "precio_pactado", "valor_acuerdo": "0", "moneda": "USD"},
    ],
)
def test_acuerdos_invalidos(cliente, cuenta_a, consignado, consignante, acuerdo):
    respuesta = consignar(cliente, cuenta_a.headers, consignado["id"], consignante["id"], acuerdo)
    assert respuesta.status_code == 422


def test_solo_se_consigna_un_vehiculo_en_consignacion_y_una_vez(
    cliente, cuenta_a, cuenta_b, consignante, acuerdo, consignado
):
    comprado = alta_vehiculo(cliente, cuenta_a)
    assert consignar(cliente, cuenta_a.headers, comprado["id"], consignante["id"]).status_code == (
        422
    )
    otra_vez = consignar(cliente, cuenta_a.headers, consignado["id"], consignante["id"])
    assert otra_vez.status_code == 409
    de_b = alta_vehiculo(cliente, cuenta_b, origen="consignacion")
    assert consignar(cliente, cuenta_a.headers, de_b["id"], consignante["id"]).status_code == 404
    futura = (hoy() + timedelta(days=1)).isoformat()
    nuevo = alta_vehiculo(cliente, cuenta_a, origen="consignacion")
    respuesta = consignar(
        cliente, cuenta_a.headers, nuevo["id"], consignante["id"], fecha_inicio=futura
    )
    assert respuesta.status_code == 422


def test_cambiar_el_acuerdo_queda_registrado(cliente, cuenta_a, acuerdo):
    url = f"/consignaciones/{acuerdo['id']}"
    nuevo = {"tipo_acuerdo": "precio_pactado", "valor_acuerdo": "9000", "moneda": "USD"}
    respuesta = cliente.patch(url, headers=cuenta_a.headers, json={**nuevo, "motivo": "Bajó"})
    assert respuesta.status_code == 200
    assert respuesta.json()["tipo_acuerdo"] == "precio_pactado"

    igual = cliente.patch(url, headers=cuenta_a.headers, json=nuevo)
    assert igual.status_code == 422

    [cambio] = cliente.get(f"{url}/cambios", headers=cuenta_a.headers).json()
    assert (cambio["tipo_acuerdo_anterior"], Decimal(cambio["valor_anterior"])) == (
        "porcentaje",
        Decimal("10"),
    )
    assert cambio["moneda_anterior"] is None
    assert (cambio["tipo_acuerdo_nuevo"], cambio["moneda_nueva"]) == ("precio_pactado", "USD")
    assert (cambio["motivo"], cambio["usuario_nombre"]) == ("Bajó", "Dueño")


def test_un_consignado_con_acuerdo_no_cambia_de_origen(cliente, cuenta_a, consignado, acuerdo):
    url = f"/vehiculos/{consignado['id']}"
    respuesta = cliente.patch(url, headers=cuenta_a.headers, json={"origen": "compra"})
    assert respuesta.status_code == 409


def test_cambiar_el_origen_resuelve_el_aviso(cliente, cuenta_a, consignado):
    url = f"/vehiculos/{consignado['id']}"
    cambios = {"origen": "compra", "costo": "8000", "moneda_costo": "USD"}
    cliente.patch(url, headers=cuenta_a.headers, json=cambios)
    assert tipos_no_leidos(cliente, cuenta_a.headers) == []


# --- Venta, ganancia y liquidación ---------------------------------------------------


@pytest.mark.parametrize(
    ("acuerdo_", "ganancia", "a_liquidar"),
    [
        ({"tipo_acuerdo": "porcentaje", "valor_acuerdo": "10"}, "1000", "9000"),
        ({"tipo_acuerdo": "monto_fijo", "valor_acuerdo": "800", "moneda": "USD"}, "800", "9200"),
        (
            {"tipo_acuerdo": "precio_pactado", "valor_acuerdo": "9300", "moneda": "USD"},
            "700",
            "9300",
        ),
    ],
)
def test_ganancia_y_liquidacion_segun_el_acuerdo(
    cliente, cuenta_a, consignado, consignante, ana, acuerdo_, ganancia, a_liquidar
):
    c = consignar(cliente, cuenta_a.headers, consignado["id"], consignante["id"], acuerdo_).json()
    venta = vender(cliente, cuenta_a.headers, consignado["id"], ana["id"], pagos=CONTADO).json()
    assert Decimal(venta["ganancia"]) == Decimal(ganancia)

    datos = ver(cliente, cuenta_a.headers, c["id"])
    assert datos["estado"] == "vendida"
    assert (Decimal(datos["a_liquidar"]), datos["moneda_a_liquidar"]) == (
        Decimal(a_liquidar),
        "USD",
    )
    # El asistente calcula la misma ganancia.
    asistente = _ventas_por_el_asistente(cliente, cuenta_a.headers)
    assert asistente["ventas"][0]["ganancia"] == int(ganancia)


def test_liquidar(cliente, cuenta_a, consignado, ana, acuerdo):
    url = f"/consignaciones/{acuerdo['id']}/liquidar"
    assert cliente.post(url, headers=cuenta_a.headers, json={}).status_code == 409  # vigente
    venta = vender(cliente, cuenta_a.headers, consignado["id"], ana["id"], pagos=CONTADO).json()

    datos = cliente.post(url, headers=cuenta_a.headers, json={}).json()
    assert datos["liquidado"] is True
    assert (Decimal(datos["monto_liquidado"]), datos["moneda_liquidacion"]) == (
        Decimal("9000"),
        "USD",
    )
    assert datos["fecha_liquidacion"] == hoy().isoformat()
    assert datos["a_liquidar"] is None
    assert cliente.post(url, headers=cuenta_a.headers, json={}).status_code == 409

    # Liquidada, la venta ya no se anula.
    anular = cliente.post(f"/ventas/{venta['id']}/anular", headers=cuenta_a.headers)
    assert anular.status_code == 409
    assert "liquidó" in anular.json()["detail"]


def test_acuerdo_en_pesos_pide_cotizacion_al_liquidar(
    cliente, cuenta_a, consignado, consignante, ana
):
    en_pesos = {"tipo_acuerdo": "monto_fijo", "valor_acuerdo": "1000000", "moneda": "ARS"}
    c = consignar(cliente, cuenta_a.headers, consignado["id"], consignante["id"], en_pesos).json()
    venta = vender(cliente, cuenta_a.headers, consignado["id"], ana["id"], pagos=CONTADO).json()
    assert venta["ganancia"] is None  # sin cotización en la venta

    datos = ver(cliente, cuenta_a.headers, c["id"])
    assert datos["a_liquidar"] is None
    assert "cotización" in datos["liquidacion_pendiente"]
    assert datos["falta_cotizacion"] is True
    url = f"/consignaciones/{c['id']}/liquidar"
    assert cliente.post(url, headers=cuenta_a.headers, json={}).status_code == 422

    datos = cliente.post(url, headers=cuenta_a.headers, json={"cotizacion_usd": "1250"}).json()
    assert Decimal(datos["monto_liquidado"]) == Decimal("9200")  # 10.000 - 800


def test_anular_la_venta_vuelve_a_vigente(cliente, cuenta_a, consignado, ana, acuerdo):
    venta = vender(cliente, cuenta_a.headers, consignado["id"], ana["id"], pagos=CONTADO).json()
    cliente.post(f"/ventas/{venta['id']}/anular", headers=cuenta_a.headers)
    datos = ver(cliente, cuenta_a.headers, acuerdo["id"])
    assert datos["estado"] == "vigente"
    assert estado_vehiculo(cliente, cuenta_a, consignado["id"]) == "disponible"
    # Vigente otra vez: se puede cambiar el acuerdo.
    nuevo = {"tipo_acuerdo": "porcentaje", "valor_acuerdo": "12"}
    url = f"/consignaciones/{acuerdo['id']}"
    assert cliente.patch(url, headers=cuenta_a.headers, json=nuevo).status_code == 200


def test_vendido_no_se_cambia_el_acuerdo(cliente, cuenta_a, consignado, ana, acuerdo):
    vender(cliente, cuenta_a.headers, consignado["id"], ana["id"], pagos=CONTADO)
    nuevo = {"tipo_acuerdo": "porcentaje", "valor_acuerdo": "12"}
    url = f"/consignaciones/{acuerdo['id']}"
    assert cliente.patch(url, headers=cuenta_a.headers, json=nuevo).status_code == 409


# --- Permuta en la venta de un consignado ---------------------------------------------

PERMUTA_Y_CONTADO = [permuta(monto="4000"), {"tipo": "contado", "monto": "6000", "moneda": "USD"}]


def test_el_vendedor_deja_la_permuta_pendiente(cliente, cuenta_a, vendedor_a, consignado, acuerdo):
    carla = alta_cliente(cliente, vendedor_a, "Carla")
    antes = len(cliente.get("/vehiculos", headers=cuenta_a.headers).json())
    respuesta = vender(cliente, vendedor_a, consignado["id"], carla["id"], pagos=PERMUTA_Y_CONTADO)
    assert respuesta.status_code == 201, respuesta.text
    linea = respuesta.json()["pagos"][0]
    assert (linea["destino_permuta"], linea["vehiculo_permuta_id"]) == (None, None)
    # No entró al stock; el dueño tiene el aviso y la liquidación espera.
    assert len(cliente.get("/vehiculos", headers=cuenta_a.headers).json()) == antes
    assert tipos_no_leidos(cliente, cuenta_a.headers) == ["permuta_pendiente"]
    datos = ver(cliente, cuenta_a.headers, acuerdo["id"])
    assert "permuta" in datos["liquidacion_pendiente"]
    url = f"/consignaciones/{acuerdo['id']}/liquidar"
    assert cliente.post(url, headers=cuenta_a.headers, json={}).status_code == 409


def test_el_vendedor_no_elige_el_destino(cliente, vendedor_a, consignado, acuerdo):
    carla = alta_cliente(cliente, vendedor_a, "Carla")
    pagos = [{**PERMUTA_Y_CONTADO[0], "destino": "agencia"}, PERMUTA_Y_CONTADO[1]]
    respuesta = vender(cliente, vendedor_a, consignado["id"], carla["id"], pagos=pagos)
    assert respuesta.status_code == 403


def test_el_dueno_deja_la_permuta_al_consignante(
    cliente, cuenta_a, vendedor_a, consignado, acuerdo
):
    carla = alta_cliente(cliente, vendedor_a, "Carla")
    venta = vender(
        cliente, vendedor_a, consignado["id"], carla["id"], pagos=PERMUTA_Y_CONTADO
    ).json()
    pago_id = venta["pagos"][0]["id"]
    url = f"/ventas/{venta['id']}/permutas/{pago_id}"
    assert cliente.post(url, headers=vendedor_a, json={"destino": "consignante"}).status_code == 403

    respuesta = cliente.post(url, headers=cuenta_a.headers, json={"destino": "consignante"})
    assert respuesta.status_code == 200
    assert respuesta.json()["pagos"][0]["destino_permuta"] == "consignante"
    assert tipos_no_leidos(cliente, cuenta_a.headers) == []
    # Le corresponden 9.000 (90 %) menos la permuta de 4.000 que se quedó.
    assert Decimal(ver(cliente, cuenta_a.headers, acuerdo["id"])["a_liquidar"]) == Decimal("5000")
    otra_vez = cliente.post(url, headers=cuenta_a.headers, json={"destino": "agencia"})
    assert otra_vez.status_code == 409


def test_el_dueno_deja_la_permuta_a_la_agencia(cliente, cuenta_a, vendedor_a, consignado, acuerdo):
    carla = alta_cliente(cliente, vendedor_a, "Carla")
    venta = vender(
        cliente, vendedor_a, consignado["id"], carla["id"], pagos=PERMUTA_Y_CONTADO
    ).json()
    url = f"/ventas/{venta['id']}/permutas/{venta['pagos'][0]['id']}"
    linea = cliente.post(url, headers=cuenta_a.headers, json={"destino": "agencia"}).json()[
        "pagos"
    ][0]
    entro = cliente.get(
        f"/vehiculos/{linea['vehiculo_permuta_id']}", headers=cuenta_a.headers
    ).json()
    assert (entro["origen"], entro["modelo"], Decimal(entro["costo"])) == (
        "permuta",
        "Gol Trend",
        Decimal("4000"),
    )
    # La agencia le paga la diferencia: la liquidación no descuenta la permuta.
    assert Decimal(ver(cliente, cuenta_a.headers, acuerdo["id"])["a_liquidar"]) == Decimal("9000")


def test_el_dueno_elige_el_destino_al_vender(cliente, cuenta_a, consignado, ana, acuerdo):
    # Para el consignante no hace falta el vehículo: no entra al stock.
    sin_vehiculo = {"tipo": "permuta", "monto": "4000", "moneda": "USD", "destino": "consignante"}
    pagos = [sin_vehiculo, PERMUTA_Y_CONTADO[1]]
    venta = vender(cliente, cuenta_a.headers, consignado["id"], ana["id"], pagos=pagos)
    assert venta.status_code == 201, venta.text
    assert venta.json()["pagos"][0]["destino_permuta"] == "consignante"
    assert tipos_no_leidos(cliente, cuenta_a.headers) == []


def test_sin_consignacion_la_permuta_no_va_al_consignante(cliente, cuenta_a, ana):
    auto = alta_vehiculo(cliente, cuenta_a, precio="10000")
    sin_vehiculo = {"tipo": "permuta", "monto": "4000", "moneda": "USD", "destino": "consignante"}
    pagos = [sin_vehiculo, PERMUTA_Y_CONTADO[1]]
    assert vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos).status_code == 422


def test_anular_resuelve_la_permuta_pendiente(cliente, cuenta_a, vendedor_a, consignado, acuerdo):
    carla = alta_cliente(cliente, vendedor_a, "Carla")
    venta = vender(
        cliente, vendedor_a, consignado["id"], carla["id"], pagos=PERMUTA_Y_CONTADO
    ).json()
    cliente.post(f"/ventas/{venta['id']}/anular", headers=cuenta_a.headers)
    assert tipos_no_leidos(cliente, cuenta_a.headers) == []
    url = f"/ventas/{venta['id']}/permutas/{venta['pagos'][0]['id']}"
    assert cliente.post(url, headers=cuenta_a.headers, json={"destino": "agencia"}).status_code == (
        409
    )


# --- Retiro ----------------------------------------------------------------------------


def test_retirar_sin_vender(cliente, cuenta_a, consignado, ana, acuerdo):
    p = presupuestar(cliente, cuenta_a.headers, consignado["id"], ana["id"]).json()
    url = f"/consignaciones/{acuerdo['id']}/retirar"
    datos = cliente.post(url, headers=cuenta_a.headers).json()
    assert datos["estado"] == "retirada"
    assert estado_vehiculo(cliente, cuenta_a, consignado["id"]) == "retirado"
    presupuesto = cliente.get(f"/presupuestos/{p['id']}", headers=cuenta_a.headers).json()
    assert presupuesto["estado"] == "rechazado"
    assert cliente.post(url, headers=cuenta_a.headers).status_code == 409


def test_no_se_retira_un_senado(cliente, cuenta_a, consignado, ana, acuerdo):
    senar(cliente, cuenta_a.headers, consignado["id"], ana["id"])
    url = f"/consignaciones/{acuerdo['id']}/retirar"
    respuesta = cliente.post(url, headers=cuenta_a.headers)
    assert respuesta.status_code == 409
    assert "seña" in respuesta.json()["detail"]


def test_un_consignado_vigente_no_se_archiva(cliente, cuenta_a, consignado, acuerdo):
    respuesta = cliente.delete(f"/vehiculos/{consignado['id']}", headers=cuenta_a.headers)
    assert respuesta.status_code == 409
    assert "retiralo desde la consignación" in respuesta.json()["detail"]


def test_borrar_un_consignado_cargado_por_error(cliente, cuenta_a, consignado, acuerdo):
    url = f"/vehiculos/{consignado['id']}/definitivo"
    assert cliente.delete(url, headers=cuenta_a.headers).status_code == 204
    assert cliente.get(
        f"/consignaciones/{acuerdo['id']}", headers=cuenta_a.headers
    ).status_code == (404)


def test_otra_agencia_no_ve_la_consignacion(cliente, cuenta_b, acuerdo):
    assert cliente.get(
        f"/consignaciones/{acuerdo['id']}", headers=cuenta_b.headers
    ).status_code == (404)
    assert cliente.get("/consignaciones", headers=cuenta_b.headers).json() == []
