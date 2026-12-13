"""Métricas del dueño: ganancia, vendidos, días en stock, vendedores, deuda y capital."""

from datetime import date, timedelta

import pytest
from sqlalchemy import text

from app.core.fechas import hoy
from tests.test_consignaciones import consignar
from tests.test_senas_y_presupuestos import alta_cliente, alta_vehiculo
from tests.test_ventas import permuta, vender


def metricas(cliente, headers, **params) -> dict:
    respuesta = cliente.get("/metricas", headers=headers, params=params)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def contado(monto: str, moneda: str = "USD") -> list[dict]:
    return [{"tipo": "contado", "monto": monto, "moneda": moneda}]


def usd(monto: str) -> list[dict]:
    return [{"moneda": "USD", "monto": monto}]


def cargado_hace(engine_dueno, vehiculo_id: str, dias: int) -> None:
    """La fecha de carga no se puede cambiar por la API."""
    with engine_dueno.begin() as conn:
        conn.execute(
            text("UPDATE vehiculo SET creado_en = now() - :dias WHERE id = :id"),
            {"dias": timedelta(days=dias), "id": vehiculo_id},
        )


def mes(fecha: date) -> str:
    return fecha.strftime("%Y-%m")


# --- Permisos y período ----------------------------------------------------------------


def test_solo_el_dueno_ve_las_metricas(cliente, vendedor_a):
    assert cliente.get("/metricas", headers=vendedor_a).status_code == 403
    assert cliente.get("/metricas").status_code == 401


def test_sin_datos_y_por_defecto_los_ultimos_12_meses(cliente, cuenta_a):
    datos = metricas(cliente, cuenta_a.headers)
    assert datos["fecha_hasta"] == hoy().isoformat()
    desde = date.fromisoformat(datos["fecha_desde"])
    assert desde.day == 1
    assert len(datos["por_mes"]) == 12
    assert datos["por_mes"][-1]["mes"] == mes(hoy())
    vacio = {"mes": mes(desde), "vendidos": 0, "ganancia": [], "sin_ganancia": 0}
    assert datos["por_mes"][0] == vacio
    assert (datos["vendidos"], datos["ganancia"], datos["dias_hasta_vender"]) == (0, [], None)
    assert datos["por_vendedor"] == []
    assert datos["stock"] == {
        "vehiculos": 0,
        "dias_promedio": None,
        "capital_invertido": [],
        "sin_costo": 0,
    }
    assert datos["deuda_consignantes"] == {"total": [], "consignaciones": 0, "sin_calcular": 0}


@pytest.mark.parametrize(
    "params",
    [
        {"fecha_desde": "2026-06-01", "fecha_hasta": "2026-05-31"},
        {"fecha_desde": "2024-01-01", "fecha_hasta": "2026-06-01"},
    ],
)
def test_periodos_invalidos(cliente, cuenta_a, params):
    assert cliente.get("/metricas", headers=cuenta_a.headers, params=params).status_code == 422


# --- Ventas, ganancia y vendedores -----------------------------------------------------


@pytest.fixture
def agencia_con_ventas(cliente, cuenta_a, vendedor_a):
    """Cuatro ventas de hoy y un stock con capital, sin costo y consignado."""
    h = cuenta_a.headers
    comprador = alta_cliente(cliente, h, "Ana")
    del_vendedor = alta_cliente(cliente, vendedor_a, "Luis")

    corolla = alta_vehiculo(cliente, cuenta_a, costo="15000", moneda_costo="USD")
    vender(cliente, h, corolla["id"], comprador["id"], pagos=contado("18500"))  # gana 3.500

    peugeot = alta_vehiculo(
        cliente,
        cuenta_a,
        marca="Peugeot",
        modelo="208",
        precio="20000000",
        moneda_precio="ARS",
        costo="16000000",
        moneda_costo="ARS",
    )
    venta = vender(
        cliente, vendedor_a, peugeot["id"], del_vendedor["id"], pagos=contado("20000000", "ARS")
    )
    assert venta.status_code == 201, venta.text

    sin_costo = alta_vehiculo(cliente, cuenta_a, precio="10000")
    venta = vender(cliente, vendedor_a, sin_costo["id"], del_vendedor["id"], pagos=contado("10000"))
    assert venta.status_code == 201, venta.text

    consignado = alta_vehiculo(cliente, cuenta_a, origen="consignacion", precio="10000")
    consignante = alta_cliente(cliente, h, "Marta")
    consignar(cliente, h, consignado["id"], consignante["id"])  # 10 % para la agencia
    vender(cliente, h, consignado["id"], comprador["id"], pagos=contado("10000"))  # gana 1.000

    alta_vehiculo(cliente, cuenta_a, costo="7000", moneda_costo="USD")  # capital
    alta_vehiculo(cliente, cuenta_a)  # sin costo
    otro = alta_vehiculo(cliente, cuenta_a, origen="consignacion")  # no es capital
    consignar(cliente, h, otro["id"], consignante["id"])
    archivado = alta_vehiculo(cliente, cuenta_a, costo="9000", moneda_costo="USD")
    assert cliente.delete(f"/vehiculos/{archivado['id']}", headers=h).status_code == 204


def test_ganancia_y_vendidos_por_moneda(cliente, cuenta_a, agencia_con_ventas):
    datos = metricas(cliente, cuenta_a.headers)
    assert datos["vendidos"] == 4
    assert datos["ganancia"] == [
        {"moneda": "ARS", "monto": "4000000.00"},
        {"moneda": "USD", "monto": "4500.00"},
    ]
    assert datos["sin_ganancia"] == 1
    este_mes = datos["por_mes"][-1]
    assert (este_mes["vendidos"], este_mes["ganancia"], este_mes["sin_ganancia"]) == (
        4,
        datos["ganancia"],
        1,
    )


def test_ventas_por_vendedor(cliente, cuenta_a, agencia_con_ventas):
    dueno, vendedor = metricas(cliente, cuenta_a.headers)["por_vendedor"]
    assert (dueno["nombre"], dueno["vendidos"]) == ("Dueño", 2)
    assert dueno["facturado"] == usd("28500.00")
    assert dueno["ganancia"] == usd("4500.00")
    assert (vendedor["nombre"], vendedor["vendidos"]) == ("Vendedor", 2)
    assert vendedor["sin_ganancia"] == 1
    assert vendedor["facturado"] == [
        {"moneda": "ARS", "monto": "20000000.00"},
        {"moneda": "USD", "monto": "10000.00"},
    ]
    assert vendedor["ganancia"] == [{"moneda": "ARS", "monto": "4000000.00"}]


def test_capital_invertido_y_deuda(cliente, cuenta_a, agencia_con_ventas):
    datos = metricas(cliente, cuenta_a.headers)
    # En stock: el de capital, el sin costo y el consignado. El archivado no cuenta.
    assert datos["stock"]["vehiculos"] == 3
    assert datos["stock"]["capital_invertido"] == usd("7000.00")
    assert datos["stock"]["sin_costo"] == 1  # el consignado no tiene costo, pero no falta
    assert datos["deuda_consignantes"] == {
        "total": usd("9000.00"),
        "consignaciones": 1,
        "sin_calcular": 0,
    }


def test_una_venta_anulada_o_fuera_del_periodo_no_cuenta(cliente, cuenta_a):
    h = cuenta_a.headers
    ana = alta_cliente(cliente, h)
    auto = alta_vehiculo(cliente, cuenta_a, costo="15000", moneda_costo="USD")
    venta = vender(cliente, h, auto["id"], ana["id"], pagos=contado("18500")).json()
    cliente.post(f"/ventas/{venta['id']}/anular", headers=h)
    viejo = alta_vehiculo(cliente, cuenta_a, costo="15000", moneda_costo="USD")
    hace_40 = (hoy() - timedelta(days=40)).isoformat()
    vender(cliente, h, viejo["id"], ana["id"], pagos=contado("18500"), fecha=hace_40)

    solo_hoy = metricas(cliente, h, fecha_desde=hoy().isoformat())
    assert (solo_hoy["vendidos"], solo_hoy["ganancia"], len(solo_hoy["por_mes"])) == (0, [], 1)
    assert metricas(cliente, h)["vendidos"] == 1


# --- Días en stock ---------------------------------------------------------------------


def test_dias_hasta_vender_y_antiguedad_del_stock(cliente, cuenta_a, engine_dueno):
    h = cuenta_a.headers
    ana = alta_cliente(cliente, h)
    # Cargado hace 50 días y vendido hace 40: tardó 10.
    lento = alta_vehiculo(cliente, cuenta_a)
    cargado_hace(engine_dueno, lento["id"], 50)
    hace_40 = hoy() - timedelta(days=40)
    vender(cliente, h, lento["id"], ana["id"], pagos=contado("18500"), fecha=hace_40.isoformat())
    # Cargado hoy con una venta de hace 5 días: cuenta como 0, no negativo.
    tarde = alta_vehiculo(cliente, cuenta_a)
    hace_5 = hoy() - timedelta(days=5)
    vender(cliente, h, tarde["id"], ana["id"], pagos=contado("18500"), fecha=hace_5.isoformat())
    # En stock: uno de hace 30 días y uno de hoy.
    cargado_hace(engine_dueno, alta_vehiculo(cliente, cuenta_a)["id"], 30)
    alta_vehiculo(cliente, cuenta_a)

    datos = metricas(cliente, h)
    assert datos["dias_hasta_vender"] == "5.0"
    assert (datos["stock"]["vehiculos"], datos["stock"]["dias_promedio"]) == (2, "15.0")
    por_mes = {m["mes"]: m["vendidos"] for m in datos["por_mes"]}
    if mes(hace_40) == mes(hace_5):
        assert por_mes[mes(hace_5)] == 2
    else:
        assert (por_mes[mes(hace_40)], por_mes[mes(hace_5)]) == (1, 1)


# --- Deuda con consignantes ------------------------------------------------------------


def test_deuda_pendiente_de_calcular_y_liquidada(cliente, cuenta_a, vendedor_a):
    h = cuenta_a.headers
    consignante = alta_cliente(cliente, h, "Marta")
    comprador = alta_cliente(cliente, vendedor_a, "Luis")
    # Un vendedor lo vende con permuta: queda pendiente hasta que el dueño elija destino.
    auto = alta_vehiculo(cliente, cuenta_a, origen="consignacion", precio="10000")
    consignar(cliente, h, auto["id"], consignante["id"])
    pagos = [permuta("4000"), *contado("6000")]
    assert vender(cliente, vendedor_a, auto["id"], comprador["id"], pagos=pagos).status_code == 201
    deuda = metricas(cliente, h)["deuda_consignantes"]
    assert deuda == {"total": [], "consignaciones": 1, "sin_calcular": 1}
    # Liquidado, ya no se debe.
    otro = alta_vehiculo(cliente, cuenta_a, origen="consignacion", precio="10000")
    segunda = consignar(cliente, h, otro["id"], consignante["id"]).json()
    vender(cliente, h, otro["id"], comprador["id"], pagos=contado("10000"))
    assert metricas(cliente, h)["deuda_consignantes"]["total"] == usd("9000.00")
    liquidar = cliente.post(f"/consignaciones/{segunda['id']}/liquidar", headers=h, json={})
    assert liquidar.status_code == 200, liquidar.text
    assert metricas(cliente, h)["deuda_consignantes"] == {
        "total": [],
        "consignaciones": 1,  # la primera, que sigue sin calcular
        "sin_calcular": 1,
    }


# --- Aislamiento -----------------------------------------------------------------------


def test_otra_agencia_no_ve_nada(cliente, cuenta_a, cuenta_b, agencia_con_ventas):
    datos = metricas(cliente, cuenta_b.headers)
    assert (datos["vendidos"], datos["por_vendedor"], datos["stock"]["vehiculos"]) == (0, [], 0)
    assert datos["deuda_consignantes"]["consignaciones"] == 0
