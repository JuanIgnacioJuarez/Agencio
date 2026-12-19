"""Datos de la agencia y su logo."""

import io

import pytest
from PIL import Image

from tests.test_fotos import AlmacenMemoria, almacen, imagen  # noqa: F401


def subir_logo(cliente, headers, datos=None):
    archivo = {"archivo": ("logo.png", datos if datos is not None else logo(), "image/png")}
    return cliente.put("/agencia/logo", headers=headers, files=archivo)


def logo(ancho=1200, alto=400) -> bytes:
    salida = io.BytesIO()
    Image.new("RGBA", (ancho, alto), (200, 80, 0, 0)).save(salida, "PNG")
    return salida.getvalue()


def test_todos_ven_los_datos_de_su_agencia(cliente, cuenta_a, vendedor_a):
    for headers in (cuenta_a.headers, vendedor_a):
        datos = cliente.get("/agencia", headers=headers).json()
        assert (datos["nombre"], datos["slug"]) == ("Agencia autos-maipu", "autos-maipu")
        assert datos["logo_url"] is None
    assert cliente.get("/agencia").status_code == 401


def test_el_dueno_edita_los_datos(cliente, cuenta_a, cuenta_b, vendedor_a):
    cambios = {"nombre": "Autos Maipú", "telefono": "261 555-1234", "email": "hola@maipu.com"}
    respuesta = cliente.patch("/agencia", headers=cuenta_a.headers, json=cambios)
    assert respuesta.status_code == 200
    assert {k: respuesta.json()[k] for k in cambios} == cambios
    # Teléfono y WhatsApp se pueden borrar; el slug no se cambia.
    borrar = {"telefono": None, "slug": "otro"}
    datos = cliente.patch("/agencia", headers=cuenta_a.headers, json=borrar).json()
    assert (datos["telefono"], datos["slug"]) == (None, "autos-maipu")
    assert (
        cliente.get("/agencia", headers=cuenta_b.headers).json()["nombre"] == "Agencia motos-lujan"
    )
    assert cliente.patch("/agencia", headers=vendedor_a, json=cambios).status_code == 403


@pytest.mark.parametrize(
    "cambios", [{"nombre": None}, {"email": None}, {"email": "no-es-un-mail"}, {"nombre": "A"}]
)
def test_datos_invalidos(cliente, cuenta_a, cambios):
    assert cliente.patch("/agencia", headers=cuenta_a.headers, json=cambios).status_code == 422


def test_subir_cambiar_y_borrar_el_logo(cliente, cuenta_a, almacen):  # noqa: F811
    respuesta = subir_logo(cliente, cuenta_a.headers)
    assert respuesta.status_code == 200, respuesta.text
    url = respuesta.json()["logo_url"]
    ruta = url.removeprefix("https://fotos.test/")
    datos, tipo = almacen.archivos[ruta]
    assert tipo == "image/png"
    with Image.open(io.BytesIO(datos)) as guardado:
        # Se achica y conserva la transparencia.
        assert (guardado.format, guardado.mode, guardado.size) == ("PNG", "RGBA", (600, 200))

    otra = subir_logo(cliente, cuenta_a.headers).json()["logo_url"]
    assert otra != url
    assert list(almacen.archivos) == [otra.removeprefix("https://fotos.test/")]  # el viejo, no

    sin_logo = cliente.delete("/agencia/logo", headers=cuenta_a.headers)
    assert sin_logo.json()["logo_url"] is None
    assert almacen.archivos == {}


def test_solo_el_dueno_sube_el_logo_y_tiene_que_ser_una_imagen(cliente, cuenta_a, vendedor_a):
    assert subir_logo(cliente, vendedor_a).status_code == 403
    assert cliente.delete("/agencia/logo", headers=vendedor_a).status_code == 403
    assert subir_logo(cliente, cuenta_a.headers, b"no es una imagen").status_code == 422


def test_el_logo_aparece_en_el_panel_publico(cliente, cuenta_a):
    url = subir_logo(cliente, cuenta_a.headers).json()["logo_url"]
    assert cliente.get("/publico/agencias/autos-maipu").json()["logo_url"] == url
