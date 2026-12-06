"""Los casos de evals/ están bien armados y el puntaje se calcula bien (sin llamar a la IA)."""

import json

import pytest

from app.ia.carga_rapida import SYSTEM, Extraccion
from evals.carga_rapida import CAMPOS, cargar_casos, evaluar, puntuar
from tests.ia_falsa import ClienteFalso

CASOS = cargar_casos()


TEXTOS = {"marca", "modelo", "version", "color_detalle", "patente"}


def respuesta_perfecta(caso: dict) -> dict:
    vacios = {campo: "" if campo in TEXTOS else None for campo in CAMPOS}
    return vacios | caso["esperado"] | {"otros_datos": []}


def test_hay_20_casos_con_ids_unicos():
    assert len(CASOS) == 20
    assert len({c["id"] for c in CASOS}) == 20


@pytest.mark.parametrize("caso", CASOS, ids=lambda c: c["id"])
def test_cada_caso_es_valido(caso):
    # Lo esperado tiene que ser algo que el esquema permite devolver.
    Extraccion.model_validate(respuesta_perfecta(caso))
    ignorar = set(caso.get("ignorar", []))
    assert ignorar <= set(CAMPOS)
    assert not ignorar & set(caso["esperado"])


@pytest.mark.parametrize("caso", CASOS, ids=lambda c: c["id"])
def test_ningun_caso_esta_en_los_ejemplos_del_prompt(caso):
    # Si estuviera, la tasa de acierto mediría memoria y no comprensión.
    assert caso["texto"] not in SYSTEM


def test_una_respuesta_perfecta_puntua_100():
    caso = CASOS[0]
    falso = ClienteFalso(json.dumps(respuesta_perfecta(caso)))
    resumen = evaluar(falso, [caso], "claude-haiku-5-5")
    assert resumen.casos_correctos == 1
    bien, total = resumen.campos_correctos
    assert bien == total > 0


def test_un_dato_inventado_cuenta_como_error():
    caso = next(c for c in CASOS if c["id"] == "gol-minimo")
    inventado = respuesta_perfecta(caso) | {"color": "rojo"}
    resultado = puntuar(caso, inventado)
    assert resultado.errores == {"color": (None, "rojo")}


def test_la_comparacion_ignora_tildes_y_mayusculas():
    caso = next(c for c in CASOS if c["id"] == "cactus-bordo")
    obtenido = respuesta_perfecta(caso) | {"marca": "CITROEN", "precio": 16200000.0}
    assert puntuar(caso, obtenido).errores == {}


def test_una_respuesta_ilegible_es_falla_del_caso():
    resumen = evaluar(ClienteFalso("no es json"), CASOS[:1], "claude-haiku-5-5")
    assert resumen.resultados[0].falla
    assert resumen.casos_correctos == 0
