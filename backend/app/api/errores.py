"""Traducción de errores de la base a respuestas HTTP claras."""

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError

# Nombre de la restricción -> mensaje para el usuario.
MENSAJES_UNICIDAD = {
    "uq_agencia_slug": "Ese nombre de URL ya está en uso por otra agencia",
    "uq_usuario_email": "Ya existe un usuario con ese email",
}


def conflicto_por_unicidad(error: IntegrityError) -> HTTPException:
    restriccion = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
    mensaje = MENSAJES_UNICIDAD.get(restriccion)
    if mensaje is None:
        raise error  # no es un duplicado conocido: es un bug, que se vea como 500
    return HTTPException(status.HTTP_409_CONFLICT, mensaje)
