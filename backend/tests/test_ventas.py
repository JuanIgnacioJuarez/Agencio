"""Ventas con pagos mixtos, seña aplicada y permutas; anulación."""

from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import update

from app.core.fechas import hoy
from app.db.session import SessionLocal, fijar_agencia
from app.models import Vehiculo
from tests.conftest import Cuenta
from tests.test_senas_y_presupuestos import (
    alta_cliente,
    alta_vehiculo,
    estado_vehiculo,
    presupuestar,
    senar,
)

# --- Ayudas ----------------------------------------------------------------------------

CONTADO = [{"tipo": "contado", "monto": "18500", "moneda": "USD"}]


def vender(cliente, headers, vehiculo_id, cliente_id, pagos=CONTADO, **datos):
    cuerpo = {"vehiculo_id": vehiculo_id, "cliente_id": cliente_id, "pagos": pagos, **datos}
    return cliente.post("/ventas", headers=headers, json=cuerpo)


def permuta(monto="6000", moneda="USD", **vehiculo) -> dict:
    """Línea de permuta con un Gol Trend que entra al stock."""
    datos = {
        "tipo_vehiculo": "auto",
        "marca": "Volkswagen",
        "modelo": "Gol Trend",
        "anio": 2015,
        "kilometraje": 120000,
        "combustible": "nafta",
        "transmision": "manual",
        "carroceria": "hatchback",
        "color": "blanco",
        "precio": "8000",
        "moneda_precio": "USD",
        **vehiculo,
    }
    return {"tipo": "permuta", "monto": monto, "moneda": moneda, "vehiculo": datos}


def forzar_estado(cuenta_headers, cliente, vehiculo_id, estado):
    agencia_id = cliente.get("/auth/yo", headers=cuenta_headers).json()["agencia_id"]
    with SessionLocal() as s:
        fijar_agencia(s, agencia_id)
        s.execute(update(Vehiculo).where(Vehiculo.id == vehiculo_id).values(estado=estado))
        s.commit()


def cantidad_de_vehiculos(cliente, cuenta: Cuenta) -> int:
    params = {"limite": 100}
    todos = cliente.get("/vehiculos", headers=cuenta.headers, params=params).json()
    retirados = cliente.get(
        "/vehiculos", headers=cuenta.headers, params={**params, "estado": "retirado"}
    ).json()
    return len(todos) + len(retirados)


@pytest.fixture
def auto(cliente, cuenta_a) -> dict:
    """Toyota Corolla de USD 18.500 con costo USD 15.000."""
    return alta_vehiculo(cliente, cuenta_a, costo="15000", moneda_costo="USD")


@pytest.fixture
def ana(cliente, cuenta_a) -> dict:
    return alta_cliente(cliente, cuenta_a.headers)


# --- Alta ------------------------------------------------------------------------------


def test_vender_de_contado(cliente, cuenta_a, auto, ana):
    respuesta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"])
    assert respuesta.status_code == 201, respuesta.text
    venta = respuesta.json()
    assert venta["estado"] == "confirmada"
    assert venta["fecha"] == hoy().isoformat()
    assert Decimal(venta["precio_final"]) == Decimal("18500")
    assert Decimal(venta["ganancia"]) == Decimal("3500")  # el dueño la ve
    assert estado_vehiculo(cliente, cuenta_a, auto["id"]) == "vendido"
    # Un vehículo vendido no se vende, no se seña ni se presupuesta.
    assert vender(cliente, cuenta_a.headers, auto["id"], ana["id"]).status_code == 409
    assert senar(cliente, cuenta_a.headers, auto["id"], ana["id"]).status_code == 409
    assert presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"]).status_code == 409


def test_pagos_mixtos_en_dos_monedas(cliente, cuenta_a, auto, ana):
    pagos = [
        {"tipo": "transferencia", "monto": "12500", "moneda": "USD", "detalle": "Galicia"},
        {"tipo": "financiado", "monto": "7500000", "moneda": "ARS", "detalle": "18 cuotas"},
    ]
    sin_cotizacion = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos)
    assert sin_cotizacion.status_code == 422
    assert "cotización" in sin_cotizacion.json()["detail"]

    venta = vender(
        cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos, cotizacion_usd="1250"
    ).json()
    assert [p["tipo"] for p in venta["pagos"]] == ["transferencia", "financiado"]


@pytest.mark.parametrize("monto", ["18000", "19000"])
def test_los_pagos_tienen_que_sumar_el_precio(cliente, cuenta_a, auto, ana, monto):
    pagos = [{"tipo": "contado", "monto": monto, "moneda": "USD"}]
    respuesta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos)
    assert respuesta.status_code == 422
    assert "sumar el precio final" in respuesta.json()["detail"]
    assert estado_vehiculo(cliente, cuenta_a, auto["id"]) == "disponible"


def test_sin_pagos_no_hay_venta(cliente, cuenta_a, auto, ana):
    assert vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=[]).status_code == 422


def test_precio_final_negociado(cliente, cuenta_a, auto, ana):
    pagos = [{"tipo": "contado", "monto": "17000", "moneda": "USD"}]
    venta = vender(
        cliente,
        cuenta_a.headers,
        auto["id"],
        ana["id"],
        pagos=pagos,
        precio_final="17000",
        moneda="USD",
    ).json()
    assert Decimal(venta["ganancia"]) == Decimal("2000")


def test_ganancia_sin_costo_o_sin_cotizacion(cliente, cuenta_a, ana):
    sin_costo = alta_vehiculo(cliente, cuenta_a)
    venta = vender(cliente, cuenta_a.headers, sin_costo["id"], ana["id"]).json()
    assert venta["ganancia"] is None

    # Costo en pesos, venta en dólares y todo pagado en dólares: no hay con qué convertir.
    en_pesos = alta_vehiculo(cliente, cuenta_a, costo="20000000", moneda_costo="ARS")
    venta = vender(cliente, cuenta_a.headers, en_pesos["id"], ana["id"]).json()
    assert venta["ganancia"] is None


@pytest.mark.parametrize("estado", ["vendido", "retirado"])
def test_no_se_vende_un_vehiculo_vendido_o_retirado(cliente, cuenta_a, auto, ana, estado):
    forzar_estado(cuenta_a.headers, cliente, auto["id"], estado)
    assert vender(cliente, cuenta_a.headers, auto["id"], ana["id"]).status_code == 409


def test_se_vende_uno_en_preparacion(cliente, cuenta_a, auto, ana):
    forzar_estado(cuenta_a.headers, cliente, auto["id"], "en_preparacion")
    assert vender(cliente, cuenta_a.headers, auto["id"], ana["id"]).status_code == 201


@pytest.mark.parametrize(("dias", "codigo"), [(0, 201), (60, 201), (61, 422), (-1, 422)])
def test_fecha_de_la_venta(cliente, cuenta_a, auto, ana, dias, codigo):
    fecha = (hoy() - timedelta(days=dias)).isoformat()
    respuesta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], fecha=fecha)
    assert respuesta.status_code == codigo


def test_no_se_vende_con_datos_de_otra_agencia(cliente, cuenta_a, cuenta_b, auto, ana):
    de_b = alta_vehiculo(cliente, cuenta_b)
    cliente_b = alta_cliente(cliente, cuenta_b.headers)
    assert vender(cliente, cuenta_a.headers, de_b["id"], ana["id"]).status_code == 404
    assert vender(cliente, cuenta_a.headers, auto["id"], cliente_b["id"]).status_code == 404


# --- Seña ------------------------------------------------------------------------------


def test_la_sena_se_aplica_sola(cliente, cuenta_a, auto, ana):
    sena = senar(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()
    pagos = [{"tipo": "contado", "monto": "17500", "moneda": "USD"}]
    venta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos).json()
    assert venta["sena_id"] == sena["id"]
    assert [(p["tipo"], Decimal(p["monto"])) for p in venta["pagos"]] == [
        ("contado", Decimal("17500")),
        ("sena", Decimal("1000")),
    ]
    datos_sena = cliente.get(f"/senas/{sena['id']}", headers=cuenta_a.headers).json()
    assert datos_sena["estado"] == "aplicada"


def test_una_sena_que_cubre_todo(cliente, cuenta_a, auto, ana):
    senar(cliente, cuenta_a.headers, auto["id"], ana["id"], monto="18500")
    respuesta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=[])
    assert respuesta.status_code == 201


def test_un_senado_solo_se_vende_a_quien_seno(cliente, cuenta_a, auto, ana):
    senar(cliente, cuenta_a.headers, auto["id"], ana["id"])
    beto = alta_cliente(cliente, cuenta_a.headers, "Beto")
    respuesta = vender(cliente, cuenta_a.headers, auto["id"], beto["id"])
    assert respuesta.status_code == 409
    assert "señado por otro cliente" in respuesta.json()["detail"]


# --- Presupuesto -----------------------------------------------------------------------


def test_venta_desde_un_presupuesto(cliente, cuenta_a, auto, ana):
    p = presupuestar(
        cliente, cuenta_a.headers, auto["id"], ana["id"], precio="18000", moneda="USD"
    ).json()
    otro = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()
    pagos = [{"tipo": "contado", "monto": "18000", "moneda": "USD"}]
    venta = vender(
        cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos, presupuesto_id=p["id"]
    ).json()
    # Sin precio final, toma el del presupuesto.
    assert Decimal(venta["precio_final"]) == Decimal("18000")
    estado = {
        x["id"]: x["estado"] for x in cliente.get("/presupuestos", headers=cuenta_a.headers).json()
    }
    assert estado[p["id"]] == "aceptado"
    assert estado[otro["id"]] == "rechazado"  # el vehículo ya se vendió


def test_presupuesto_de_otro_vehiculo_o_rechazado(cliente, cuenta_a, auto, ana):
    otro_auto = alta_vehiculo(cliente, cuenta_a)
    p = presupuestar(cliente, cuenta_a.headers, otro_auto["id"], ana["id"]).json()
    respuesta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], presupuesto_id=p["id"])
    assert respuesta.status_code == 422

    p = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()
    cliente.post(f"/presupuestos/{p['id']}/rechazar", headers=cuenta_a.headers)
    respuesta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], presupuesto_id=p["id"])
    assert respuesta.status_code == 409


def test_presupuesto_vencido(cliente, cuenta_a, auto, ana, monkeypatch):
    p = presupuestar(cliente, cuenta_a.headers, auto["id"], ana["id"], validez_dias=3).json()
    vence = hoy() + timedelta(days=4)
    monkeypatch.setattr("app.api.presupuestos.hoy", lambda: vence)
    monkeypatch.setattr("app.api.ventas.hoy", lambda: vence)
    respuesta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], presupuesto_id=p["id"])
    assert respuesta.status_code == 409


# --- Permuta ---------------------------------------------------------------------------


def test_la_permuta_da_de_alta_el_vehiculo_que_entra(cliente, cuenta_a, vendedor_a, auto):
    carla = alta_cliente(cliente, vendedor_a, "Carla")
    pagos = [permuta(), {"tipo": "contado", "monto": "12500", "moneda": "USD"}]
    respuesta = vender(cliente, vendedor_a, auto["id"], carla["id"], pagos=pagos)
    assert respuesta.status_code == 201, respuesta.text
    venta = respuesta.json()
    linea = venta["pagos"][0]
    assert linea["destino_permuta"] == "agencia"

    # El dueño lo ve con costo = valor que se le tomó; el vendedor, sin costo.
    url = f"/vehiculos/{linea['vehiculo_permuta_id']}"
    entro = cliente.get(url, headers=cuenta_a.headers).json()
    assert (entro["origen"], entro["estado"], entro["sucursal_id"]) == (
        "permuta",
        "en_preparacion",
        auto["sucursal_id"],
    )
    assert (Decimal(entro["costo"]), entro["moneda_costo"]) == (Decimal("6000"), "USD")
    assert "costo" not in cliente.get(url, headers=vendedor_a).json()
    # Tiene costo: no genera aviso de costo pendiente.
    avisos = cliente.get("/notificaciones", headers=cuenta_a.headers).json()
    assert all(a["vehiculo_id"] != entro["id"] for a in avisos)


def test_la_permuta_puede_quedar_disponible(cliente, cuenta_a, auto, ana):
    pagos = [permuta(estado="disponible"), {"tipo": "contado", "monto": "12500", "moneda": "USD"}]
    venta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos).json()
    entro_id = venta["pagos"][0]["vehiculo_permuta_id"]
    assert estado_vehiculo(cliente, cuenta_a, entro_id) == "disponible"


@pytest.mark.parametrize(
    "linea",
    [
        {"tipo": "permuta", "monto": "6000", "moneda": "USD"},  # sin vehículo
        {**permuta(), "tipo": "contado"},  # vehículo sin permuta
        permuta(estado="vendido"),
        permuta(carroceria="scooter"),  # reglas del vehículo
        {"tipo": "sena", "monto": "18500", "moneda": "USD"},  # la seña entra sola
    ],
)
def test_lineas_invalidas(cliente, cuenta_a, auto, ana, linea):
    respuesta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=[linea])
    assert respuesta.status_code == 422


def test_todo_o_nada(cliente, cuenta_a, auto, ana):
    """Si la base rechaza la venta al final, no queda ni el vehículo de la permuta."""
    assert vender(cliente, cuenta_a.headers, auto["id"], ana["id"]).status_code == 201
    # Simula una carrera: el vehículo figura disponible aunque ya tiene venta confirmada.
    forzar_estado(cuenta_a.headers, cliente, auto["id"], "disponible")
    antes = cantidad_de_vehiculos(cliente, cuenta_a)

    pagos = [permuta(), {"tipo": "contado", "monto": "12500", "moneda": "USD"}]
    respuesta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos)
    assert respuesta.status_code == 409
    assert cantidad_de_vehiculos(cliente, cuenta_a) == antes
    assert estado_vehiculo(cliente, cuenta_a, auto["id"]) == "disponible"


# --- Permisos --------------------------------------------------------------------------


def test_el_vendedor_ve_solo_sus_ventas_y_sin_ganancia(cliente, cuenta_a, vendedor_a, auto, ana):
    carla = alta_cliente(cliente, vendedor_a, "Carla")
    otro = alta_vehiculo(cliente, cuenta_a)
    # Ana es del dueño: para el vendedor no existe.
    assert vender(cliente, vendedor_a, auto["id"], ana["id"]).status_code == 404
    suya = vender(cliente, vendedor_a, otro["id"], carla["id"]).json()
    assert "ganancia" not in suya
    ajena = vender(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()

    assert [v["id"] for v in cliente.get("/ventas", headers=vendedor_a).json()] == [suya["id"]]
    assert cliente.get(f"/ventas/{ajena['id']}", headers=vendedor_a).status_code == 404
    assert len(cliente.get("/ventas", headers=cuenta_a.headers).json()) == 2


def test_el_dueno_asigna_la_venta_a_un_vendedor(cliente, cuenta_a, vendedor_a, auto, ana):
    vendedor_id = cliente.get("/auth/yo", headers=vendedor_a).json()["id"]
    dueno_id = cliente.get("/auth/yo", headers=cuenta_a.headers).json()["id"]
    venta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], usuario_id=vendedor_id).json()
    assert venta["usuario_id"] == vendedor_id
    assert len(cliente.get("/ventas", headers=vendedor_a).json()) == 1

    # El vendedor no se la asigna a otro.
    carla = alta_cliente(cliente, vendedor_a, "Carla")
    otro = alta_vehiculo(cliente, cuenta_a)
    respuesta = vender(cliente, vendedor_a, otro["id"], carla["id"], usuario_id=dueno_id)
    assert respuesta.status_code == 403


def test_no_se_asigna_a_un_usuario_de_otra_agencia(cliente, cuenta_a, cuenta_b, auto, ana):
    de_b = cliente.get("/auth/yo", headers=cuenta_b.headers).json()["id"]
    respuesta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], usuario_id=de_b)
    assert respuesta.status_code == 422


def test_filtros_del_listado(cliente, cuenta_a, auto, ana):
    vieja = (hoy() - timedelta(days=30)).isoformat()
    vender(cliente, cuenta_a.headers, auto["id"], ana["id"], fecha=vieja)
    otro = alta_vehiculo(cliente, cuenta_a)
    vender(cliente, cuenta_a.headers, otro["id"], ana["id"])
    desde = (hoy() - timedelta(days=7)).isoformat()
    ventas = cliente.get("/ventas", headers=cuenta_a.headers, params={"fecha_desde": desde}).json()
    assert [v["vehiculo_id"] for v in ventas] == [otro["id"]]


# --- Anulación -------------------------------------------------------------------------


def test_anular_devuelve_el_vehiculo_y_archiva_la_permuta(cliente, cuenta_a, auto, ana):
    pagos = [permuta(), {"tipo": "contado", "monto": "12500", "moneda": "USD"}]
    venta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos).json()
    entro_id = venta["pagos"][0]["vehiculo_permuta_id"]

    respuesta = cliente.post(f"/ventas/{venta['id']}/anular", headers=cuenta_a.headers)
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "anulada"
    assert estado_vehiculo(cliente, cuenta_a, auto["id"]) == "disponible"
    assert estado_vehiculo(cliente, cuenta_a, entro_id) == "retirado"
    # Ya anulada no se vuelve a anular, y el vehículo se puede vender de nuevo.
    otra_vez = cliente.post(f"/ventas/{venta['id']}/anular", headers=cuenta_a.headers)
    assert otra_vez.status_code == 409
    assert vender(cliente, cuenta_a.headers, auto["id"], ana["id"]).status_code == 201


def test_anular_vuelve_la_sena_a_vigente(cliente, cuenta_a, auto, ana):
    sena = senar(cliente, cuenta_a.headers, auto["id"], ana["id"]).json()
    pagos = [{"tipo": "contado", "monto": "17500", "moneda": "USD"}]
    venta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos).json()
    cliente.post(f"/ventas/{venta['id']}/anular", headers=cuenta_a.headers)
    assert estado_vehiculo(cliente, cuenta_a, auto["id"]) == "senado"
    datos = cliente.get(f"/senas/{sena['id']}", headers=cuenta_a.headers).json()
    assert datos["estado"] == "vigente"


def test_no_se_anula_si_la_permuta_ya_se_seno(cliente, cuenta_a, auto, ana):
    pagos = [
        permuta(estado="disponible"),
        {"tipo": "contado", "monto": "12500", "moneda": "USD"},
    ]
    venta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos).json()
    entro_id = venta["pagos"][0]["vehiculo_permuta_id"]
    beto = alta_cliente(cliente, cuenta_a.headers, "Beto")
    senar(cliente, cuenta_a.headers, entro_id, beto["id"])

    respuesta = cliente.post(f"/ventas/{venta['id']}/anular", headers=cuenta_a.headers)
    assert respuesta.status_code == 409
    assert "permuta" in respuesta.json()["detail"]
    # No cambió nada.
    assert estado_vehiculo(cliente, cuenta_a, auto["id"]) == "vendido"
    assert estado_vehiculo(cliente, cuenta_a, entro_id) == "senado"


def test_solo_el_dueno_anula(cliente, cuenta_a, vendedor_a, cuenta_b, auto):
    carla = alta_cliente(cliente, vendedor_a, "Carla")
    venta = vender(cliente, vendedor_a, auto["id"], carla["id"]).json()
    assert cliente.post(f"/ventas/{venta['id']}/anular", headers=vendedor_a).status_code == 403
    url = f"/ventas/{venta['id']}/anular"
    assert cliente.post(url, headers=cuenta_b.headers).status_code == 404


# --- Borrado real ----------------------------------------------------------------------


def test_no_se_borra_un_vehiculo_vendido_ni_uno_de_permuta(cliente, cuenta_a, auto, ana):
    pagos = [permuta(), {"tipo": "contado", "monto": "12500", "moneda": "USD"}]
    venta = vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos=pagos).json()
    cliente.post(f"/ventas/{venta['id']}/anular", headers=cuenta_a.headers)
    entro_id = venta["pagos"][0]["vehiculo_permuta_id"]
    for vehiculo_id, motivo in ((auto["id"], "ventas"), (entro_id, "permuta")):
        url = f"/vehiculos/{vehiculo_id}/definitivo"
        respuesta = cliente.delete(url, headers=cuenta_a.headers)
        assert respuesta.status_code == 409
        assert motivo in respuesta.json()["detail"]


def test_senas_y_ventas_traen_los_nombres(cliente, cuenta_a, auto, ana):
    sena = cliente.post(
        "/senas",
        headers=cuenta_a.headers,
        json={"vehiculo_id": auto["id"], "cliente_id": ana["id"], "monto": "500", "moneda": "USD"},
    ).json()
    nombre_auto = f"{auto['marca']} {auto['modelo']} {auto['anio']}"
    assert sena["cliente_nombre"] == f"{ana['nombre']} {ana['apellido']}"
    assert sena["vehiculo_nombre"] == nombre_auto

    precio = Decimal(auto["precio"]) - 500
    pagos = [{"tipo": "contado", "monto": str(precio), "moneda": auto["moneda_precio"]}]
    assert vender(cliente, cuenta_a.headers, auto["id"], ana["id"], pagos).status_code == 201
    venta = cliente.get("/ventas", headers=cuenta_a.headers).json()[0]
    assert venta["vehiculo_nombre"] == nombre_auto
    assert venta["cliente_nombre"] == sena["cliente_nombre"]
    yo = cliente.get("/auth/yo", headers=cuenta_a.headers).json()
    assert venta["vendedor_nombre"] == yo["nombre"]
    senas = cliente.get("/senas", headers=cuenta_a.headers).json()
    assert senas[0]["estado"] == "aplicada"
    assert senas[0]["cliente_nombre"] == sena["cliente_nombre"]
