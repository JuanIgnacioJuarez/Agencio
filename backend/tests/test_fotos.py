"""Fotos de vehículos: validación de imágenes, permisos, aislamiento y almacenamiento.

Los tests usan un almacenamiento en memoria: no tocan el disco ni R2.
"""

import io

import pytest
from PIL import Image

from app.almacenamiento import AlmacenLocal, get_almacen
from app.core.config import Settings
from app.imagenes import ANCHOS_CHICOS, LADO_MAXIMO, MAX_BYTES
from app.main import app
from tests.conftest import Cuenta, json_vehiculo

POR_FOTO = 2 + len(ANCHOS_CHICOS)  # el original, sus versiones chicas y la vista previa


class AlmacenMemoria:
    def __init__(self):
        self.archivos: dict[str, tuple[bytes, str]] = {}

    def guardar(self, ruta: str, datos: bytes, tipo: str) -> None:
        self.archivos[ruta] = (datos, tipo)

    def borrar(self, ruta: str) -> None:
        self.archivos.pop(ruta, None)

    def url(self, ruta: str) -> str:
        return f"https://fotos.test/{ruta}"

    def leer(self, ruta: str) -> bytes | None:
        return self.archivos[ruta][0] if ruta in self.archivos else None


@pytest.fixture(autouse=True)
def almacen():
    memoria = AlmacenMemoria()
    app.dependency_overrides[get_almacen] = lambda: memoria
    yield memoria
    app.dependency_overrides.pop(get_almacen, None)


def imagen(ancho=400, alto=300, formato="JPEG", exif=None, modo="RGB") -> bytes:
    salida = io.BytesIO()
    extra = {"exif": exif} if exif is not None else {}
    Image.new(modo, (ancho, alto), "red" if modo == "RGB" else 1).save(salida, formato, **extra)
    return salida.getvalue()


def exif_de_celular(orientacion: int = 1) -> Image.Exif:
    exif = Image.Exif()
    exif[0x010F] = "Apple"  # marca del teléfono
    exif[0x0112] = orientacion
    gps = exif.get_ifd(0x8825)
    gps[1], gps[2] = "S", (32.0, 53.0, 0.0)  # latitud de Mendoza
    return exif


@pytest.fixture
def vehiculo(cliente, cuenta_a: Cuenta) -> str:
    datos = json_vehiculo(cuenta_a.sucursal_id)
    return cliente.post("/vehiculos", headers=cuenta_a.headers, json=datos).json()["id"]


def subir(cliente, headers, vehiculo_id, datos=None, nombre="foto.jpg"):
    archivo = {"archivo": (nombre, datos if datos is not None else imagen(), "image/jpeg")}
    return cliente.post(f"/vehiculos/{vehiculo_id}/fotos", headers=headers, files=archivo)


def guardada(almacen: AlmacenMemoria, foto: dict) -> Image.Image:
    ruta = foto["url"].removeprefix("https://fotos.test/")
    return Image.open(io.BytesIO(almacen.archivos[ruta][0]))


# --- Subida -------------------------------------------------------------------------------


def test_la_primera_foto_es_la_portada(cliente, cuenta_a, vehiculo, almacen):
    respuesta = subir(cliente, cuenta_a.headers, vehiculo)
    assert respuesta.status_code == 201
    foto = respuesta.json()
    assert (foto["orden"], foto["es_portada"]) == (0, True)
    assert foto["url"].endswith(".webp")
    assert list(almacen.archivos.values())[0][1] == "image/webp"

    segunda = subir(cliente, cuenta_a.headers, vehiculo).json()
    assert (segunda["orden"], segunda["es_portada"]) == (1, False)


def test_la_ruta_no_se_puede_adivinar(cliente, cuenta_a, vehiculo):
    foto = subir(cliente, cuenta_a.headers, vehiculo).json()
    assert foto["id"] in foto["url"]  # id aleatorio, no un número correlativo
    assert vehiculo in foto["url"]


def test_se_guarda_como_webp_achicada(cliente, cuenta_a, vehiculo, almacen):
    foto = subir(cliente, cuenta_a.headers, vehiculo, imagen(4000, 3000)).json()
    archivo = guardada(almacen, foto)
    assert archivo.format == "WEBP"
    assert archivo.size == (LADO_MAXIMO, 1440)  # mantiene la proporción
    assert (foto["ancho"], foto["alto"]) == archivo.size


def test_se_guardan_versiones_chicas(cliente, cuenta_a, vehiculo, almacen):
    foto = subir(cliente, cuenta_a.headers, vehiculo, imagen(4000, 3000, exif=exif_de_celular()))
    url = foto.json()["url"]
    for ancho, alto in ((480, 360), (960, 720)):
        chica = guardada(almacen, {"url": url.replace(".webp", f"-{ancho}.webp")})
        assert (chica.format, chica.size) == ("WEBP", (ancho, alto))
        assert not chica.getexif()  # sin la ubicación, igual que la grande


def test_se_guarda_la_foto_de_la_vista_previa(cliente, cuenta_a, vehiculo, almacen):
    # Vertical y chica: igual sale apaisada y con la medida que declara la página.
    foto = subir(cliente, cuenta_a.headers, vehiculo, imagen(600, 800, exif=exif_de_celular()))
    previa = guardada(almacen, {"url": foto.json()["url"].replace(".webp", "-previa.jpg")})
    assert (previa.format, previa.size) == ("JPEG", (1200, 630))
    assert not previa.getexif()


def test_una_foto_angosta_tiene_igual_todas_sus_versiones(cliente, cuenta_a, vehiculo, almacen):
    url = subir(cliente, cuenta_a.headers, vehiculo, imagen(400, 300)).json()["url"]
    assert guardada(almacen, {"url": url.replace(".webp", "-960.webp")}).size == (400, 300)


def test_se_borran_los_metadatos_y_la_ubicacion(cliente, cuenta_a, vehiculo, almacen):
    original = imagen(exif=exif_de_celular())
    assert Image.open(io.BytesIO(original)).getexif().get_ifd(0x8825)  # tenía GPS
    foto = subir(cliente, cuenta_a.headers, vehiculo, original).json()
    archivo = guardada(almacen, foto)
    assert not archivo.getexif()
    assert "exif" not in archivo.info


def test_se_respeta_la_rotacion_de_la_camara(cliente, cuenta_a, vehiculo, almacen):
    # Orientación 6: el celular estaba vertical; los píxeles vienen acostados.
    foto = subir(cliente, cuenta_a.headers, vehiculo, imagen(400, 300, exif=exif_de_celular(6)))
    assert guardada(almacen, foto.json()).size == (300, 400)


def test_acepta_png_y_webp(cliente, cuenta_a, vehiculo):
    assert subir(cliente, cuenta_a.headers, vehiculo, imagen(formato="PNG")).status_code == 201
    assert subir(cliente, cuenta_a.headers, vehiculo, imagen(formato="WEBP")).status_code == 201


# --- Archivos que no se aceptan -----------------------------------------------------------


def test_un_archivo_que_no_es_imagen_se_rechaza(cliente, cuenta_a, vehiculo, almacen):
    # La extensión y el tipo dicen JPG, pero el contenido no lo es.
    respuesta = subir(cliente, cuenta_a.headers, vehiculo, b"<?php echo 'hola'; ?>")
    assert respuesta.status_code == 422
    assert almacen.archivos == {}


def test_un_formato_no_admitido_se_rechaza(cliente, cuenta_a, vehiculo):
    respuesta = subir(cliente, cuenta_a.headers, vehiculo, imagen(formato="GIF"), "foto.gif")
    assert respuesta.status_code == 422
    assert "JPG, PNG o WebP" in respuesta.json()["detail"]


def test_una_foto_demasiado_pesada_se_rechaza(cliente, cuenta_a, vehiculo, almacen):
    respuesta = subir(cliente, cuenta_a.headers, vehiculo, b"\xff" * (MAX_BYTES + 1))
    assert respuesta.status_code == 413
    assert almacen.archivos == {}


def test_una_bomba_de_descompresion_se_rechaza(cliente, cuenta_a, vehiculo):
    # 100 megapíxeles de un solo color: el archivo pesa poco, pero decodificado
    # ocuparía cientos de MB de memoria.
    bomba = imagen(10_000, 10_000, formato="PNG", modo="1")
    assert len(bomba) < 1024 * 1024
    assert subir(cliente, cuenta_a.headers, vehiculo, bomba).status_code == 422


def test_hasta_20_fotos_por_vehiculo(cliente, cuenta_a, vehiculo):
    chica = imagen(10, 10)
    for _ in range(20):
        assert subir(cliente, cuenta_a.headers, vehiculo, chica).status_code == 201
    assert subir(cliente, cuenta_a.headers, vehiculo, chica).status_code == 409


# --- Portada, orden y borrado --------------------------------------------------------------


def test_cambiar_la_portada_deja_una_sola(cliente, cuenta_a, vehiculo):
    primera = subir(cliente, cuenta_a.headers, vehiculo).json()
    segunda = subir(cliente, cuenta_a.headers, vehiculo).json()
    url = f"/vehiculos/{vehiculo}/fotos/{segunda['id']}/portada"
    fotos = cliente.put(url, headers=cuenta_a.headers).json()
    portadas = [f["id"] for f in fotos if f["es_portada"]]
    assert portadas == [segunda["id"]]
    assert primera["id"] in [f["id"] for f in fotos]


def test_reordenar_las_fotos(cliente, cuenta_a, vehiculo):
    ids = [subir(cliente, cuenta_a.headers, vehiculo).json()["id"] for _ in range(3)]
    nuevo = [ids[2], ids[0], ids[1]]
    url = f"/vehiculos/{vehiculo}/fotos/orden"
    fotos = cliente.put(url, headers=cuenta_a.headers, json={"ids": nuevo}).json()
    assert [f["id"] for f in fotos] == nuevo


def test_reordenar_exige_todas_las_fotos(cliente, cuenta_a, vehiculo):
    ids = [subir(cliente, cuenta_a.headers, vehiculo).json()["id"] for _ in range(2)]
    url = f"/vehiculos/{vehiculo}/fotos/orden"
    assert cliente.put(url, headers=cuenta_a.headers, json={"ids": ids[:1]}).status_code == 422
    repetidas = {"ids": [ids[0], ids[0]]}
    assert cliente.put(url, headers=cuenta_a.headers, json=repetidas).status_code == 422


def test_borrar_la_portada_pasa_la_portada_a_la_siguiente(cliente, cuenta_a, vehiculo, almacen):
    primera = subir(cliente, cuenta_a.headers, vehiculo).json()
    segunda = subir(cliente, cuenta_a.headers, vehiculo).json()
    url = f"/vehiculos/{vehiculo}/fotos/{primera['id']}"
    assert cliente.delete(url, headers=cuenta_a.headers).status_code == 204

    fotos = cliente.get(f"/vehiculos/{vehiculo}/fotos", headers=cuenta_a.headers).json()
    assert [(f["id"], f["es_portada"]) for f in fotos] == [(segunda["id"], True)]
    assert len(almacen.archivos) == POR_FOTO  # los archivos también se borraron


# --- Permisos y aislamiento ----------------------------------------------------------------


def test_el_vendedor_puede_subir_fotos(cliente, vendedor_a, vehiculo):
    assert subir(cliente, vendedor_a, vehiculo).status_code == 201


def test_otra_agencia_no_ve_ni_toca_las_fotos(cliente, cuenta_a, cuenta_b, vehiculo, almacen):
    foto = subir(cliente, cuenta_a.headers, vehiculo).json()
    base = f"/vehiculos/{vehiculo}/fotos"
    assert cliente.get(base, headers=cuenta_b.headers).status_code == 404
    assert subir(cliente, cuenta_b.headers, vehiculo).status_code == 404
    url = f"{base}/{foto['id']}"
    assert cliente.delete(url, headers=cuenta_b.headers).status_code == 404
    assert cliente.put(f"{url}/portada", headers=cuenta_b.headers).status_code == 404
    assert len(almacen.archivos) == POR_FOTO


def test_una_foto_de_otro_vehiculo_no_se_encuentra(cliente, cuenta_a, vehiculo):
    otro = cliente.post(
        "/vehiculos", headers=cuenta_a.headers, json=json_vehiculo(cuenta_a.sucursal_id)
    ).json()["id"]
    foto = subir(cliente, cuenta_a.headers, otro).json()
    url = f"/vehiculos/{vehiculo}/fotos/{foto['id']}"
    assert cliente.delete(url, headers=cuenta_a.headers).status_code == 404


def test_un_vehiculo_archivado_no_cambia_sus_fotos(cliente, cuenta_a, vehiculo):
    subir(cliente, cuenta_a.headers, vehiculo)
    cliente.delete(f"/vehiculos/{vehiculo}", headers=cuenta_a.headers)
    assert subir(cliente, cuenta_a.headers, vehiculo).status_code == 409
    # Verlas sí.
    fotos = cliente.get(f"/vehiculos/{vehiculo}/fotos", headers=cuenta_a.headers)
    assert len(fotos.json()) == 1


def test_sin_sesion_no_se_suben_fotos(cliente, vehiculo, almacen):
    assert subir(cliente, {}, vehiculo).status_code == 401
    assert almacen.archivos == {}


# --- Almacenamiento y configuración --------------------------------------------------------


def test_el_almacen_local_guarda_y_borra(tmp_path):
    almacen = AlmacenLocal(tmp_path, "http://localhost:8000/media/")
    almacen.guardar("a/b/foto.webp", b"datos", "image/webp")
    assert (tmp_path / "a/b/foto.webp").read_bytes() == b"datos"
    assert almacen.url("a/b/foto.webp") == "http://localhost:8000/media/a/b/foto.webp"
    almacen.borrar("a/b/foto.webp")
    assert not (tmp_path / "a/b/foto.webp").exists()


def test_el_almacen_local_no_escribe_fuera_de_su_carpeta(tmp_path):
    almacen = AlmacenLocal(tmp_path / "media", "http://localhost:8000/media")
    with pytest.raises(ValueError):
        almacen.guardar("../fuera.txt", b"x", "text/plain")


def test_r2_exige_todas_sus_variables():
    with pytest.raises(ValueError, match="R2_BUCKET"):
        Settings(
            _env_file=None,  # solo lo que se pasa acá, no el .env de desarrollo
            almacen="r2",
            r2_account_id="a",
            r2_access_key_id="b",
            r2_secret_access_key="c",
            r2_url_publica="https://fotos.test",
        )


def test_fuera_de_local_las_fotos_van_a_r2():
    with pytest.raises(ValueError, match="ALMACEN=r2"):
        Settings(_env_file=None, entorno="produccion", jwt_secret="x" * 40, almacen="local")


def test_la_lista_del_stock_trae_la_portada(cliente, cuenta_a, vehiculo):
    otro = cliente.post(
        "/vehiculos", headers=cuenta_a.headers, json=json_vehiculo(cuenta_a.sucursal_id)
    ).json()
    primera = subir(cliente, cuenta_a.headers, vehiculo).json()
    subir(cliente, cuenta_a.headers, vehiculo)

    stock = {v["id"]: v for v in cliente.get("/vehiculos", headers=cuenta_a.headers).json()}
    assert stock[vehiculo]["portada_url"] == primera["url"]
    assert stock[otro["id"]]["portada_url"] is None
