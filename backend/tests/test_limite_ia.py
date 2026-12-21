"""Límite de gasto mensual de IA por agencia."""

from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.core.fechas import ahora
from app.ia.limite import inicio_del_mes, proximo_mes
from tests.conftest import json_vehiculo
from tests.ia_falsa import ClienteFalso, usando


@pytest.fixture
def vehiculo(cliente, cuenta_a):
    datos = json_vehiculo(cuenta_a.sucursal_id)
    return cliente.post("/vehiculos", headers=cuenta_a.headers, json=datos).json()


@pytest.fixture
def gastar(engine_dueno):
    """Registra un gasto de IA de una agencia, como si ya hubiera usado la API."""

    def registrar(slug: str, usd: str, cuando=None):
        with engine_dueno.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO uso_ia (agencia_id, funcion, modelo, input_tokens,"
                    " output_tokens, costo_usd, latencia_ms, creado_en)"
                    " SELECT id, 'asistente', 'claude-sonnet-5-5', 1000, 100, :usd, 900, :cuando"
                    " FROM agencia WHERE slug = :slug"
                ),
                {"slug": slug, "usd": Decimal(usd), "cuando": cuando or ahora()},
            )

    return registrar


def describir(cliente, cuenta, vehiculo):
    return cliente.post(f"/vehiculos/{vehiculo['id']}/descripcion", headers=cuenta.headers)


def test_al_llegar_al_limite_no_se_llama_a_la_api(cliente, cuenta_a, vehiculo, gastar):
    gastar(cuenta_a.slug, "9.9999")  # la llamada falsa cuesta USD 0,000132
    ia = ClienteFalso("Texto de venta")
    with usando(ia):
        assert describir(cliente, cuenta_a, vehiculo).status_code == 200
        respuesta = describir(cliente, cuenta_a, vehiculo)  # ya pasó los USD 10
    assert respuesta.status_code == 429
    detalle = respuesta.json()["detail"]
    assert "toda la IA incluida en tu plan" in detalle
    assert proximo_mes() in detalle
    assert "USD" not in detalle  # el costo de la IA es de la plataforma, no de la agencia
    assert len(ia.pedidos) == 1  # la segunda no llegó a la API


def test_el_asistente_tambien_respeta_el_limite(cliente, cuenta_a, gastar):
    gastar(cuenta_a.slug, "10")
    ia = ClienteFalso("Hola")
    with usando(ia):
        respuesta = cliente.post("/asistente", headers=cuenta_a.headers, json={"mensaje": "Hola"})
    assert respuesta.status_code == 429
    assert ia.pedidos == []


def test_lo_del_mes_pasado_no_cuenta(cliente, cuenta_a, vehiculo, gastar):
    gastar(cuenta_a.slug, "50", cuando=inicio_del_mes() - timedelta(seconds=1))
    with usando(ClienteFalso("Texto")):
        assert describir(cliente, cuenta_a, vehiculo).status_code == 200


def test_el_gasto_de_otra_agencia_no_cuenta(cliente, cuenta_a, cuenta_b, vehiculo, gastar):
    gastar(cuenta_b.slug, "50")
    with usando(ClienteFalso("Texto")):
        assert describir(cliente, cuenta_a, vehiculo).status_code == 200


def test_una_agencia_puede_tener_un_limite_propio(
    cliente, cuenta_a, vehiculo, gastar, engine_dueno
):
    gastar(cuenta_a.slug, "15")
    with engine_dueno.begin() as conn:
        conn.execute(
            text("UPDATE agencia SET limite_ia_usd_mensual = 20 WHERE slug = :s"),
            {"s": cuenta_a.slug},
        )
    with usando(ClienteFalso("Texto")):
        assert describir(cliente, cuenta_a, vehiculo).status_code == 200


def test_el_dueno_ve_cuanto_gasto_y_su_limite(cliente, cuenta_a, gastar):
    gastar(cuenta_a.slug, "1.5")
    gastar(cuenta_a.slug, "3", cuando=inicio_del_mes() - timedelta(days=3))
    uso = cliente.get("/uso-ia", headers=cuenta_a.headers).json()
    assert Decimal(uso["gastado_mes_usd"]) == Decimal("1.5")
    assert Decimal(uso["limite_mes_usd"]) == Decimal("10")
    assert Decimal(uso["costo_usd"]) == Decimal("4.5")  # el total histórico sigue igual
