"""Las páginas públicas con las etiquetas de la vista previa del link."""

import re
import uuid
from html import unescape

import httpx
import pytest
from sqlalchemy import update

from app.api import paginas
from app.db.session import SessionLocal, fijar_agencia
from app.models import Agencia, Presupuesto
from tests.conftest import datos_foto
from tests.test_publico import (
    COSTO,
    PATENTE,
    agencia_id,
    alta_presupuesto,
    alta_vehiculo,
    en_la_agencia,
)

INDEX = '<html><head><title>Agencio</title></head><body><div id="root"></div></body></html>'


@pytest.fixture(autouse=True)
def sitio(monkeypatch):
    """El index.html del frontend, sin salir a la red."""
    monkeypatch.setattr(paginas, "_guardado", None)
    monkeypatch.setattr(paginas, "_bajar", lambda: INDEX)


@pytest.fixture
def auto(cliente, cuenta_a) -> dict:
    return alta_vehiculo(cliente, cuenta_a)


def con_foto(cliente, cuenta, vehiculo_id: str) -> str:
    id_agencia = agencia_id(cliente, cuenta)
    foto = datos_foto(id_agencia, uuid.UUID(vehiculo_id))
    ruta = foto.ruta
    with SessionLocal() as s:
        fijar_agencia(s, id_agencia)
        s.add(foto)
        s.commit()
    return ruta.removesuffix(".webp")


def etiquetas(html: str) -> dict[str, str]:
    pares = re.findall(r'<meta (?:property|name)="([^"]+)" content="([^"]*)" />', html)
    return {k: unescape(v) for k, v in pares}


def test_un_vehiculo_muestra_nombre_precio_y_foto(cliente, cuenta_a, auto):
    ruta = con_foto(cliente, cuenta_a, auto["id"])
    respuesta = cliente.get(f"/paginas/autos-maipu/{auto['id']}")
    assert respuesta.status_code == 200
    assert '<div id="root"></div>' in respuesta.text  # sigue siendo la página del sitio
    og = etiquetas(respuesta.text)
    nombre = f"{auto['marca']} {auto['modelo']} {auto['anio']}"
    assert og["og:title"].startswith(f"{nombre} · ")
    assert re.search(r"(USD|\$) [\d.]+$", og["og:title"])
    assert og["og:description"].endswith("Agencia autos-maipu")
    assert og["og:image"].endswith(f"{ruta}-previa.jpg")
    assert og["og:url"].endswith(f"/autos-maipu/{auto['id']}")
    assert PATENTE not in respuesta.text and COSTO not in respuesta.text


def test_el_catalogo_muestra_la_agencia_y_el_ultimo_con_foto(cliente, cuenta_a, auto):
    ruta = con_foto(cliente, cuenta_a, auto["id"])
    alta_vehiculo(cliente, cuenta_a, patente="AC111AC")  # más nuevo, sin foto
    og = etiquetas(cliente.get("/paginas/autos-maipu").text)
    assert og["og:title"] == "Agencia autos-maipu"
    assert og["og:image"].endswith(f"{ruta}-previa.jpg")


def test_el_presupuesto_no_muestra_precio_ni_cliente(cliente, cuenta_a, auto):
    con_foto(cliente, cuenta_a, auto["id"])
    p = alta_presupuesto(cliente, cuenta_a, auto["id"], precio="17777", moneda="USD")
    respuesta = cliente.get(f"/paginas/p/{p['token_publico']}")
    og = etiquetas(respuesta.text)
    assert og["og:title"].startswith(f"Presupuesto: {auto['marca']}")
    assert "og:image" in og
    assert "17.777" not in respuesta.text and "17777" not in respuesta.text
    assert "Ana" not in respuesta.text
    assert og["robots"] == "noindex"
    assert respuesta.headers["X-Robots-Tag"] == "noindex"
    assert "no-store" in respuesta.headers["Cache-Control"]


def test_un_presupuesto_rechazado_solo_nombra_a_la_agencia(cliente, cuenta_a, auto):
    con_foto(cliente, cuenta_a, auto["id"])
    p = alta_presupuesto(cliente, cuenta_a, auto["id"])
    en_la_agencia(agencia_id(cliente, cuenta_a), update(Presupuesto).values(estado="rechazado"))
    respuesta = cliente.get(f"/paginas/p/{p['token_publico']}")
    og = etiquetas(respuesta.text)
    assert (og["og:title"], og["og:description"]) == ("Presupuesto", "Agencia autos-maipu")
    assert "og:image" not in og and auto["modelo"] not in respuesta.text


def test_lo_que_carga_la_agencia_va_escapado(cliente, cuenta_a):
    malo = '"><script>x()</script>\\1'
    v = alta_vehiculo(cliente, cuenta_a, version=malo)
    respuesta = cliente.get(f"/paginas/autos-maipu/{v['id']}")
    assert "<script>" not in respuesta.text
    assert malo in etiquetas(respuesta.text)["og:description"]


def test_una_agencia_pausada_no_muestra_vehiculos(cliente, cuenta_a, auto):
    con_foto(cliente, cuenta_a, auto["id"])
    pausa = update(Agencia).values(estado_suscripcion="solo_lectura")
    en_la_agencia(agencia_id(cliente, cuenta_a), pausa)
    assert "og:image" not in etiquetas(cliente.get("/paginas/autos-maipu").text)
    assert cliente.get(f"/paginas/autos-maipu/{auto['id']}").status_code == 404


@pytest.mark.parametrize(
    "camino", ["no-existe", f"autos-maipu/{uuid.uuid4()}", "autos-maipu/cortado", "p/inventado"]
)
def test_lo_que_no_existe_da_la_pagina_sin_etiquetas(cliente, cuenta_a, camino):
    respuesta = cliente.get(f"/paginas/{camino}")
    assert (respuesta.status_code, respuesta.text) == (404, INDEX)


def test_si_el_sitio_no_contesta_sirve_la_ultima_copia(cliente, cuenta_a, monkeypatch):
    def caido():
        raise httpx.ConnectError("caído")

    assert cliente.get("/paginas/autos-maipu").status_code == 200
    vencida = (0.0, paginas._guardado[1])
    monkeypatch.setattr(paginas, "_bajar", caido)
    monkeypatch.setattr(paginas, "_guardado", vencida)
    assert cliente.get("/paginas/autos-maipu").status_code == 200
    monkeypatch.setattr(paginas, "_guardado", None)
    assert cliente.get("/paginas/autos-maipu").status_code == 503
