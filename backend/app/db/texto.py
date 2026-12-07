"""Búsqueda de texto que no distingue mayúsculas ni tildes ("perez" encuentra "Pérez").

Con translate() de PostgreSQL, sin la extensión unaccent: no hace falta instalar nada
en la base. Alcanza para el español.
"""

import unicodedata

from sqlalchemy import ColumnElement, func

CON_TILDE = "áéíóúüñàèìòùäëïöç"
SIN_TILDE = "aeiouunaeiouaeioc"


def sin_tildes(texto: str) -> str:
    normal = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in normal if unicodedata.category(c) != "Mn")


def contiene(columna, palabra: str) -> ColumnElement[bool]:
    patron = (
        "%"
        + sin_tildes(palabra).replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
        + "%"
    )
    return func.translate(func.lower(columna), CON_TILDE, SIN_TILDE).like(patron)
