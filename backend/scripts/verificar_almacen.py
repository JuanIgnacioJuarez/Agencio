"""Verifica que el almacenamiento de fotos configurado en .env funcione de punta a punta.

    uv run python -m scripts.verificar_almacen

Sube una imagen de prueba, la descarga por su URL pública (como lo haría el catálogo),
revisa los encabezados y la borra. No toca la base de datos.
"""

import io
import sys
import time
import uuid

import httpx
from PIL import Image

from app.almacenamiento import CACHE_INMUTABLE, AlmacenR2, get_almacen
from app.core.config import get_settings
from app.imagenes import TIPO


def paso(texto: str) -> None:
    print(f"→ {texto}...", end=" ", flush=True)


def main() -> None:
    try:
        almacen = get_almacen()
    except Exception as error:  # variables de R2 incompletas
        sys.exit(f"Configuración inválida: {error}")
    print(f"Almacenamiento: {get_settings().almacen}")
    if not isinstance(almacen, AlmacenR2):
        print("(ALMACEN=local: para probar R2, poné ALMACEN=r2 en backend/.env)")

    salida = io.BytesIO()
    Image.new("RGB", (64, 64), "orange").save(salida, "WEBP")
    datos = salida.getvalue()
    ruta = f"pruebas/{uuid.uuid4()}.webp"

    paso("Subiendo un archivo de prueba")
    almacen.guardar(ruta, datos, TIPO)
    print("ok")

    url = almacen.url(ruta)
    paso(f"Descargándolo por la URL pública ({url})")
    respuesta = None
    for _ in range(5):  # un dominio r2.dev recién activado puede tardar unos segundos
        respuesta = httpx.get(url, timeout=10)
        if respuesta.status_code == 200:
            break
        time.sleep(2)
    if respuesta.status_code != 200 or respuesta.content != datos:
        almacen.borrar(ruta)
        sys.exit(f"FALLA: respondió {respuesta.status_code}. ¿Está activado el acceso público?")
    print("ok")
    print(f"   Content-Type: {respuesta.headers.get('content-type')}")
    print(f"   Cache-Control: {respuesta.headers.get('cache-control')}")
    if respuesta.headers.get("content-type") != TIPO:
        print("   AVISO: el Content-Type no es image/webp")
    if isinstance(almacen, AlmacenR2) and respuesta.headers.get("cache-control") != CACHE_INMUTABLE:
        print("   AVISO: el Cache-Control no es el esperado")

    paso("Borrándolo")
    almacen.borrar(ruta)
    if isinstance(almacen, AlmacenR2):
        try:
            almacen.cliente.head_object(Bucket=almacen.bucket, Key=ruta)
            sys.exit("FALLA: el archivo sigue en el bucket")
        except almacen.cliente.exceptions.ClientError:
            pass
    print("ok")
    print("\nEl almacenamiento funciona.")


if __name__ == "__main__":
    main()
