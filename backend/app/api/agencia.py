"""Datos de la agencia de la sesión y su logo.

Todos los ven (el panel los muestra); solo el dueño los cambia (docs, roles y permisos:
"Datos de la agencia y suscripción"). El logo va en el panel público y en el PDF del
presupuesto.
"""

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.almacenamiento import Almacen
from app.api.deps import DB, Dueno, UsuarioActual
from app.api.fotos import AlmacenDep
from app.imagenes import MAX_BYTES, TIPO_LOGO, ImagenInvalida, preparar
from app.models import Agencia
from app.schemas.agencia import AgenciaEditar, AgenciaSalida

log = logging.getLogger(__name__)

router = APIRouter(prefix="/agencia", tags=["agencia"])


def _salida(agencia: Agencia, almacen: Almacen) -> AgenciaSalida:
    return AgenciaSalida(
        nombre=agencia.nombre,
        slug=agencia.slug,
        email=agencia.email,
        telefono=agencia.telefono,
        whatsapp=agencia.whatsapp,
        logo_url=almacen.url(agencia.logo_ruta) if agencia.logo_ruta else None,
    )


def _borrar_archivo(almacen: Almacen, ruta: str | None) -> None:
    # Después del commit: si falla, queda un archivo huérfano, nunca una fila sin archivo.
    if ruta is None:
        return
    try:
        almacen.borrar(ruta)
    except Exception:
        log.exception("No se pudo borrar el logo anterior %s", ruta)


@router.get("", response_model=AgenciaSalida)
def ver(db: DB, usuario: UsuarioActual, almacen: AlmacenDep):
    return _salida(db.get(Agencia, usuario.agencia_id), almacen)


@router.patch("", response_model=AgenciaSalida)
def editar(datos: AgenciaEditar, db: DB, usuario: Dueno, almacen: AlmacenDep):
    agencia = db.get(Agencia, usuario.agencia_id)
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(agencia, campo, valor)
    db.commit()
    return _salida(agencia, almacen)


@router.put("/logo", response_model=AgenciaSalida)
def subir_logo(
    db: DB,
    usuario: Dueno,
    almacen: AlmacenDep,
    archivo: Annotated[UploadFile, File(description="JPG, PNG o WebP, hasta 15 MB")],
):
    datos = archivo.file.read(MAX_BYTES + 1)
    if len(datos) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "El logo pesa más de 15 MB")
    try:
        imagen = preparar(datos, logo=True)
    except ImagenInvalida as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error

    agencia = db.get(Agencia, usuario.agencia_id)
    anterior = agencia.logo_ruta
    # Un archivo nuevo por cada logo: la ruta nunca cambia de contenido y se puede cachear.
    ruta = f"agencias/{agencia.id}/logo/{uuid.uuid4()}.png"
    almacen.guardar(ruta, imagen.datos, TIPO_LOGO)
    agencia.logo_ruta = ruta
    try:
        db.commit()
    except Exception:
        db.rollback()
        almacen.borrar(ruta)
        raise
    _borrar_archivo(almacen, anterior)
    return _salida(agencia, almacen)


@router.delete("/logo", response_model=AgenciaSalida)
def borrar_logo(db: DB, usuario: Dueno, almacen: AlmacenDep):
    agencia = db.get(Agencia, usuario.agencia_id)
    anterior, agencia.logo_ruta = agencia.logo_ruta, None
    db.commit()
    _borrar_archivo(almacen, anterior)
    return _salida(agencia, almacen)
