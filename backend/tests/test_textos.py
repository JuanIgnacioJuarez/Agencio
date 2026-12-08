"""Textos de la agencia y su búsqueda de texto completo."""

import pytest

from app.api import textos

FINANCIACION = {
    "titulo": "Financiación",
    "contenido": "Ofrecemos créditos prendarios de hasta 48 cuotas con el Banco Nación.",
}
GARANTIA = {
    "titulo": "Garantía",
    "contenido": "Todos los usados tienen 3 meses de garantía de motor y caja.",
}
PERMUTAS = {
    "titulo": "Permutas",
    "contenido": "Tomamos tu usado como parte de pago, previa revisión mecánica.",
}


@pytest.fixture
def cargados(cliente, cuenta_a):
    for datos in (FINANCIACION, GARANTIA, PERMUTAS):
        respuesta = cliente.post("/textos", headers=cuenta_a.headers, json=datos)
        assert respuesta.status_code == 201, respuesta.text


def buscar(cliente, headers, texto):
    respuesta = cliente.get("/textos", headers=headers, params={"buscar": texto})
    assert respuesta.status_code == 200, respuesta.text
    return [t["titulo"] for t in respuesta.json()]


# --- Permisos --------------------------------------------------------------------------


def test_el_dueno_carga_edita_y_borra(cliente, cuenta_a):
    creado = cliente.post("/textos", headers=cuenta_a.headers, json=GARANTIA).json()
    editado = cliente.patch(
        f"/textos/{creado['id']}", headers=cuenta_a.headers, json={"contenido": "6 meses"}
    )
    assert editado.json()["contenido"] == "6 meses"
    assert buscar(cliente, cuenta_a.headers, "garantia") == ["Garantía"]
    borrado = cliente.delete(f"/textos/{creado['id']}", headers=cuenta_a.headers)
    assert borrado.status_code == 204
    assert cliente.get("/textos", headers=cuenta_a.headers).json() == []


def test_el_vendedor_lee_pero_no_edita(cliente, cuenta_a, vendedor_a, cargados):
    lista = cliente.get("/textos", headers=vendedor_a).json()
    assert len(lista) == 3
    assert cliente.post("/textos", headers=vendedor_a, json=GARANTIA).status_code == 403
    texto_id = lista[0]["id"]
    assert cliente.patch(f"/textos/{texto_id}", headers=vendedor_a, json={}).status_code == 403
    assert cliente.delete(f"/textos/{texto_id}", headers=vendedor_a).status_code == 403


def test_otra_agencia_no_los_ve_ni_los_encuentra(cliente, cuenta_a, cuenta_b, cargados):
    texto_id = cliente.get("/textos", headers=cuenta_a.headers).json()[0]["id"]
    assert cliente.get("/textos", headers=cuenta_b.headers).json() == []
    assert buscar(cliente, cuenta_b.headers, "financiacion garantia permuta") == []
    editar = cliente.patch(f"/textos/{texto_id}", headers=cuenta_b.headers, json={"titulo": "x"})
    assert editar.status_code == 404


def test_titulo_repetido_y_campos_vacios(cliente, cuenta_a, cargados):
    repetido = cliente.post("/textos", headers=cuenta_a.headers, json=GARANTIA)
    assert repetido.status_code == 409
    vacio = cliente.post(
        "/textos", headers=cuenta_a.headers, json={"titulo": " ", "contenido": "x"}
    )
    assert vacio.status_code == 422
    texto_id = cliente.get("/textos", headers=cuenta_a.headers).json()[0]["id"]
    nulo = cliente.patch(f"/textos/{texto_id}", headers=cuenta_a.headers, json={"titulo": None})
    assert nulo.status_code == 422


def test_hay_un_maximo_de_textos(cliente, cuenta_a, monkeypatch):
    monkeypatch.setattr(textos, "MAX_TEXTOS", 1)
    assert cliente.post("/textos", headers=cuenta_a.headers, json=GARANTIA).status_code == 201
    assert cliente.post("/textos", headers=cuenta_a.headers, json=PERMUTAS).status_code == 409


# --- Búsqueda --------------------------------------------------------------------------


def test_no_distingue_tildes_ni_mayusculas(cliente, cuenta_a, cargados):
    assert buscar(cliente, cuenta_a.headers, "FINANCIACION") == ["Financiación"]
    assert buscar(cliente, cuenta_a.headers, "garantía") == ["Garantía"]


def test_encuentra_por_la_raiz_de_la_palabra(cliente, cuenta_a, cargados):
    # "cuota" y "cuotas", "permuta" y "permutas": el diccionario español las reduce igual.
    assert buscar(cliente, cuenta_a.headers, "¿en cuántas cuota?") == ["Financiación"]
    assert buscar(cliente, cuenta_a.headers, "permuta") == ["Permutas"]


def test_alcanza_con_una_palabra_y_ordena_por_relevancia(cliente, cuenta_a, cargados):
    # Pregunta con palabras de dos textos: aparecen los dos; el que coincide en el
    # título y en más palabras va primero.
    resultado = buscar(cliente, cuenta_a.headers, "garantia del motor o permuta")
    assert resultado[0] == "Garantía"
    assert set(resultado) == {"Garantía", "Permutas"}


def test_no_encuentra_sinonimos(cliente, cuenta_a, cargados):
    """El límite de buscar por palabras: 'préstamo' no aparece en ningún texto. Por eso la
    herramienta le pide al modelo que incluya sinónimos."""
    assert buscar(cliente, cuenta_a.headers, "préstamo") == []
    assert buscar(cliente, cuenta_a.headers, "préstamo credito") == ["Financiación"]


@pytest.mark.parametrize("texto", ["de la o", "a & b | !(c", "':*", "___", "¿?"])
def test_textos_raros_no_rompen_la_busqueda(cliente, cuenta_a, cargados, texto):
    respuesta = cliente.get("/textos", headers=cuenta_a.headers, params={"buscar": texto})
    assert respuesta.status_code == 200
