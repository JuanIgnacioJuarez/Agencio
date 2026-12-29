"""Los archivos de una foto: el original y sus versiones chicas.

Las chicas no están en la base: su ruta sale de la del original ("abc.webp" →
"abc-480.webp"). Se guardan y se borran siempre juntas, por eso pasan por acá.
"""

from app.almacenamiento import Almacen
from app.imagenes import ANCHOS_CHICOS, TIPO, Imagen


def ruta_chica(ruta: str, ancho: int) -> str:
    return f"{ruta.removesuffix('.webp')}-{ancho}.webp"


def guardar_chicas(almacen: Almacen, ruta: str, imagen: Imagen) -> None:
    for ancho, datos in imagen.chicas.items():
        almacen.guardar(ruta_chica(ruta, ancho), datos, TIPO)


def guardar_foto(almacen: Almacen, ruta: str, imagen: Imagen) -> None:
    almacen.guardar(ruta, imagen.datos, TIPO)
    guardar_chicas(almacen, ruta, imagen)


def borrar_foto(almacen: Almacen, ruta: str) -> None:
    almacen.borrar(ruta)
    for ancho in ANCHOS_CHICOS:
        almacen.borrar(ruta_chica(ruta, ancho))
