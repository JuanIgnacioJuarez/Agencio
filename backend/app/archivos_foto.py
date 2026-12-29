"""Los archivos de una foto: el original, sus versiones chicas y la de la vista previa.

Las derivadas no están en la base: su ruta sale de la del original ("abc.webp" →
"abc-480.webp", "abc-previa.jpg"). Se guardan y se borran siempre juntas, por eso pasan
por acá.
"""

from app.almacenamiento import Almacen
from app.imagenes import ANCHOS_CHICOS, TIPO, Imagen


def ruta_chica(ruta: str, ancho: int) -> str:
    return f"{ruta.removesuffix('.webp')}-{ancho}.webp"


def ruta_previa(ruta: str) -> str:
    """Sirve también con la URL."""
    return f"{ruta.removesuffix('.webp')}-previa.jpg"


def guardar_derivadas(almacen: Almacen, ruta: str, imagen: Imagen) -> None:
    for ancho, datos in imagen.chicas.items():
        almacen.guardar(ruta_chica(ruta, ancho), datos, TIPO)
    # Última: si está, están todas (lo usa scripts/generar_fotos_chicas.py).
    if imagen.previa:
        almacen.guardar(ruta_previa(ruta), imagen.previa, "image/jpeg")


def guardar_foto(almacen: Almacen, ruta: str, imagen: Imagen) -> None:
    almacen.guardar(ruta, imagen.datos, TIPO)
    guardar_derivadas(almacen, ruta, imagen)


def borrar_foto(almacen: Almacen, ruta: str) -> None:
    almacen.borrar(ruta)
    for ancho in ANCHOS_CHICOS:
        almacen.borrar(ruta_chica(ruta, ancho))
    almacen.borrar(ruta_previa(ruta))
