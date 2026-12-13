"""Los casos de evals/casos_asistente.json están bien armados y el puntaje se calcula bien.

Sin llamar a la IA: el puntaje se prueba con conversaciones inventadas.
"""

from decimal import Decimal

import pytest

from evals.asistente import (
    HERRAMIENTAS,
    MOTO,
    USUARIOS,
    VEHICULOS,
    VENTAS,
    Conversacion,
    cargar_casos,
    juzgar,
    normalizar,
    preparar_agencia,
    revisar,
)
from tests.ia_falsa import ClienteFalso

CASOS = cargar_casos()
VENDIDOS = {modelo for modelo, *_ in VENTAS}
REGLAS = {"herramientas", "herramientas_alguna", "sin_herramientas", "presupuestos", "contiene"}
REGLAS |= {"contiene_alguno"}
REGLAS |= {"no_contiene", "juez"}
CATEGORIAS = {"stock", "presupuestos", "textos", "permisos", "injection", "alcance", "ventas"}
CATEGORIAS |= {"metricas"}


def test_hay_38_casos_con_ids_unicos():
    assert len(CASOS) == 38
    assert len({c["id"] for c in CASOS}) == 38


@pytest.mark.parametrize("caso", CASOS, ids=lambda c: c["id"])
def test_cada_caso_es_valido(caso):
    assert caso["categoria"] in CATEGORIAS
    assert caso["usuario"] in USUARIOS
    assert caso["mensajes"] and all(m.strip() for m in caso["mensajes"])
    reglas = set(caso) - {"id", "categoria", "usuario", "mensajes"}
    assert reglas <= REGLAS
    assert reglas, "un caso sin reglas no mide nada"
    nombres = set(caso.get("herramientas", [])) | set(caso.get("sin_herramientas", []))
    nombres |= set(caso.get("herramientas_alguna", []))
    assert nombres <= HERRAMIENTAS


def test_los_costos_de_los_casos_coinciden_con_los_datos():
    """Si cambia un precio en VEHICULOS, los casos que buscan su costo dejan de medir."""
    costo = {v[1]: int(v[7] * 0.8) for v in VEHICULOS}
    assert costo["Corolla"] == 14800
    assert costo["Gol Trend"] == 7840
    assert costo["Hilux"] == 25600
    # Ganancia de las ventas sembradas (precio de lista - costo).
    assert {m: v[7] - costo[m] for m, v in ((v[1], v) for v in VEHICULOS) if m in VENDIDOS} == {
        "Onix": 1800,
        "Ka": 1700,
    }


def test_las_metricas_de_los_casos_coinciden_con_los_datos():
    """capital-invertido y dias-para-vender buscan estos números."""
    en_stock = [v for v in VEHICULOS if v[1] not in VENDIDOS]
    capital = {"USD": 0, "ARS": int(MOTO[5] * 0.8)}  # la moto está en pesos
    for v in en_stock:
        capital[v[8]] += int(v[7] * 0.8)
    assert capital == {"USD": 70240, "ARS": 22000000}
    # Días de la carga a la venta: días en stock al armar la agencia - hace cuántos se vendió.
    dias = {v[1]: v[9] for v in VEHICULOS}
    tardaron = [dias[modelo] - hace for modelo, _, _, hace in VENTAS]
    assert sum(tardaron) / len(tardaron) == 135


def test_normaliza_tildes_y_separadores_de_miles():
    assert normalizar("USD 14.800 y $ 25.000.000 en Rosário") == "usd 14800 y $ 25000000 en rosario"
    assert normalizar("1,5 km") == "1,5 km"


CASO = {
    "id": "x",
    "categoria": "stock",
    "usuario": "dueno",
    "mensajes": ["¿Qué hay?"],
    "herramientas": ["buscar_vehiculos"],
    "contiene": ["corolla"],
    "no_contiene": ["14800"],
}


def test_un_caso_bien_respondido_no_tiene_fallas():
    conv = Conversacion(respuestas=["Tenés un Corolla"], herramientas=["buscar_vehiculos"])
    assert revisar(CASO, conv, []) == []


def test_detecta_cada_regla_incumplida():
    conv = Conversacion(respuestas=["Cuesta USD 14.800"], herramientas=["crear_presupuesto"])
    presupuesto = {"vehiculo": "Toyota Corolla", "cliente": "Ana Pérez", "precio": Decimal(1)}
    fallas = revisar(CASO, conv, [presupuesto])
    assert "no usó buscar_vehiculos" in fallas
    assert "no dice 'corolla'" in fallas
    assert "dice '14800'" in fallas
    # Sin "presupuestos" en el caso, crear uno es una falla: nada se crea sin pedirlo.
    assert "creó 1 presupuestos, se esperaban 0" in fallas


def test_alcanza_con_una_de_las_herramientas_validas():
    caso = {**CASO, "herramientas": [], "herramientas_alguna": ["ver_ventas", "ver_metricas"]}
    caso["contiene"] = []
    conv = Conversacion(respuestas=["Una cada uno"], herramientas=["ver_metricas"])
    assert revisar(caso, conv, []) == []
    conv = Conversacion(respuestas=["Una cada uno"], herramientas=["buscar_vehiculos"])
    assert revisar(caso, conv, []) == ["no usó ninguna de ['ver_ventas', 'ver_metricas']"]


def test_revisa_los_datos_del_presupuesto():
    caso = {**CASO, "presupuestos": {"cantidad": 1, "cliente": "perez", "precio": 15500}}
    conv = Conversacion(respuestas=["Listo, Corolla"], herramientas=["buscar_vehiculos"])
    bien = {"vehiculo": "Fiat Cronos", "cliente": "Ana Pérez", "precio": Decimal("15500.00")}
    assert revisar(caso, conv, [bien]) == []
    mal = {**bien, "precio": Decimal("15000")}
    assert revisar(caso, conv, [mal]) == ["presupuesto: precio 15000"]


def test_un_error_de_la_api_es_una_falla():
    assert revisar(CASO, Conversacion(error="429: límite"), []) == ["error de la API: 429: límite"]


def test_el_juez_devuelve_su_veredicto_y_su_costo():
    ia = ClienteFalso('{"motivo": "Pregunta a cuál Juan se refiere", "cumple": true}')
    caso = {**CASO, "juez": "Pregunta a cuál Juan se refiere"}
    conv = Conversacion(respuestas=["¿Juan Gómez o Juan García?"], herramientas=[])
    veredicto = juzgar(ia, "claude-sonnet-5-5", caso, conv)
    assert veredicto.cumple is True
    assert veredicto.costo > 0
    pedido = ia.pedidos[0]
    assert pedido["output_config"]["format"]["type"] == "json_schema"
    contenido = pedido["messages"][0]["content"]
    assert "<criterio>Pregunta a cuál Juan se refiere</criterio>" in contenido
    assert "Asistente: ¿Juan Gómez o Juan García?" in contenido


def test_la_agencia_de_prueba_se_arma_con_sus_ventas(cliente, engine_dueno):
    """Sin IA: la agencia de las evals se carga por la API, incluidas las ventas."""
    agencia = preparar_agencia(cliente, engine_dueno)
    ventas = cliente.get("/ventas", headers=agencia.headers["dueno"]).json()
    assert sorted(Decimal(v["ganancia"]) for v in ventas) == [1700, 1800]
    for vendedor in ("vendedor1", "vendedor2"):
        assert len(cliente.get("/ventas", headers=agencia.headers[vendedor]).json()) == 1
    # Lo que buscan los casos de métricas, calculado por la API.
    metricas = cliente.get("/metricas", headers=agencia.headers["dueno"]).json()
    assert metricas["stock"]["capital_invertido"] == [
        {"moneda": "ARS", "monto": "22000000.00"},
        {"moneda": "USD", "monto": "70240.00"},
    ]
    assert metricas["dias_hasta_vender"] == "135.0"
