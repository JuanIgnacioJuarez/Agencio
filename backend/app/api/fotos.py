"""Fotos de los vehículos.

Las suben el dueño y los vendedores (son parte de cargar y editar un vehículo), mientras
el vehículo se pueda editar. La primera foto queda como portada.

Orden de las operaciones con el almacenamiento:
- Al subir: primero el archivo, después la fila. Si la base falla, se borra el archivo.
- Al borrar: primero la fila, después el archivo. Si el almacenamiento falla, queda un
  archivo huérfano (inofensivo: nadie lo referencia), nunca una fila sin archivo.
"""

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.almacenamiento import Almacen, get_almacen
from app.api.deps import DB, UsuarioActual
from app.api.vehiculos import obtener_vehiculo
from app.archivos_foto import borrar_foto, guardar_foto
from app.imagenes import MAX_BYTES, ImagenInvalida, preparar
from app.models import FotoVehiculo, Vehiculo
from app.schemas.foto import FotoSalida, OrdenFotos
from app.schemas.vehiculo import ESTADOS_EDITABLES

log = logging.getLogger(__name__)

router = APIRouter(prefix="/vehiculos/{vehiculo_id}/fotos", tags=["fotos"])

AlmacenDep = Annotated[Almacen, Depends(get_almacen)]
MAX_FOTOS = 20


def _salida(foto: FotoVehiculo, almacen: Almacen) -> FotoSalida:
    return FotoSalida(
        id=foto.id,
        url=almacen.url(foto.ruta),
        orden=foto.orden,
        es_portada=foto.es_portada,
        ancho=foto.ancho,
        alto=foto.alto,
    )


def _fotos(db: DB, vehiculo_id: uuid.UUID) -> list[FotoVehiculo]:
    consulta = (
        select(FotoVehiculo)
        .where(FotoVehiculo.vehiculo_id == vehiculo_id)
        .order_by(FotoVehiculo.orden, FotoVehiculo.creado_en)
    )
    return list(db.scalars(consulta))


def _vehiculo_editable(db: DB, vehiculo_id: uuid.UUID) -> Vehiculo:
    vehiculo = obtener_vehiculo(db, vehiculo_id)  # 404 si no existe o es de otra agencia
    if vehiculo.estado not in ESTADOS_EDITABLES:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Las fotos de un vehículo {vehiculo.estado.value} no se pueden cambiar",
        )
    return vehiculo


def _obtener_foto(db: DB, vehiculo_id: uuid.UUID, foto_id: uuid.UUID) -> FotoVehiculo:
    foto = db.get(FotoVehiculo, foto_id)
    if foto is None or foto.vehiculo_id != vehiculo_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foto no encontrada")
    return foto


@router.get("", response_model=list[FotoSalida])
def listar(vehiculo_id: uuid.UUID, db: DB, _: UsuarioActual, almacen: AlmacenDep):
    obtener_vehiculo(db, vehiculo_id)
    return [_salida(f, almacen) for f in _fotos(db, vehiculo_id)]


@router.post("", response_model=FotoSalida, status_code=status.HTTP_201_CREATED)
def subir(
    vehiculo_id: uuid.UUID,
    db: DB,
    usuario: UsuarioActual,
    almacen: AlmacenDep,
    archivo: Annotated[UploadFile, File(description="JPG, PNG o WebP, hasta 15 MB")],
):
    vehiculo = _vehiculo_editable(db, vehiculo_id)
    cantidad, ultimo_orden = db.execute(
        select(func.count(), func.max(FotoVehiculo.orden)).where(
            FotoVehiculo.vehiculo_id == vehiculo.id
        )
    ).one()
    if cantidad >= MAX_FOTOS:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Un vehículo tiene hasta {MAX_FOTOS} fotos")

    # Se lee como mucho un byte más del límite: alcanza para saber si se pasa sin
    # cargar en memoria un archivo gigante.
    datos = archivo.file.read(MAX_BYTES + 1)
    if len(datos) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "La foto pesa más de 15 MB")
    try:
        imagen = preparar(datos)
    except ImagenInvalida as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error

    foto_id = uuid.uuid4()
    foto = FotoVehiculo(
        id=foto_id,
        agencia_id=usuario.agencia_id,
        vehiculo_id=vehiculo.id,
        # La ruta lleva ids imposibles de adivinar: el bucket es público (lo lee el
        # catálogo), pero nadie puede listar ni adivinar las fotos de otro vehículo.
        ruta=f"agencias/{usuario.agencia_id}/vehiculos/{vehiculo.id}/{foto_id}.webp",
        orden=0 if ultimo_orden is None else ultimo_orden + 1,
        es_portada=cantidad == 0,
        ancho=imagen.ancho,
        alto=imagen.alto,
        tamano_bytes=len(imagen.datos),
    )
    guardar_foto(almacen, foto.ruta, imagen)
    try:
        db.add(foto)
        db.commit()
    except IntegrityError as error:
        # Dos primeras fotos a la vez: las dos quisieron ser portada.
        db.rollback()
        borrar_foto(almacen, foto.ruta)
        raise HTTPException(status.HTTP_409_CONFLICT, "Probá subir la foto de nuevo") from error
    except Exception:
        db.rollback()
        borrar_foto(almacen, foto.ruta)
        raise
    return _salida(foto, almacen)


@router.put("/{foto_id}/portada", response_model=list[FotoSalida])
def elegir_portada(
    vehiculo_id: uuid.UUID, foto_id: uuid.UUID, db: DB, _: UsuarioActual, almacen: AlmacenDep
):
    _vehiculo_editable(db, vehiculo_id)
    foto = _obtener_foto(db, vehiculo_id, foto_id)
    # Primero se saca la portada actual: el índice único no admite dos a la vez.
    db.execute(
        update(FotoVehiculo)
        .where(FotoVehiculo.vehiculo_id == vehiculo_id, FotoVehiculo.id != foto.id)
        .values(es_portada=False)
    )
    foto.es_portada = True
    db.commit()
    return [_salida(f, almacen) for f in _fotos(db, vehiculo_id)]


@router.put("/orden", response_model=list[FotoSalida])
def ordenar(
    vehiculo_id: uuid.UUID, datos: OrdenFotos, db: DB, _: UsuarioActual, almacen: AlmacenDep
):
    _vehiculo_editable(db, vehiculo_id)
    fotos = {f.id: f for f in _fotos(db, vehiculo_id)}
    if len(datos.ids) != len(set(datos.ids)) or set(datos.ids) != fotos.keys():
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Mandá todas las fotos del vehículo, cada una una sola vez",
        )
    for orden, foto_id in enumerate(datos.ids):
        fotos[foto_id].orden = orden
    db.commit()
    return [_salida(f, almacen) for f in _fotos(db, vehiculo_id)]


@router.delete("/{foto_id}", status_code=status.HTTP_204_NO_CONTENT)
def borrar(
    vehiculo_id: uuid.UUID, foto_id: uuid.UUID, db: DB, _: UsuarioActual, almacen: AlmacenDep
) -> None:
    _vehiculo_editable(db, vehiculo_id)
    foto = _obtener_foto(db, vehiculo_id, foto_id)
    era_portada, ruta = foto.es_portada, foto.ruta
    db.delete(foto)
    db.flush()
    if era_portada:  # la siguiente pasa a ser la portada
        restantes = _fotos(db, vehiculo_id)
        if restantes:
            restantes[0].es_portada = True
    db.commit()
    try:
        borrar_foto(almacen, ruta)
    except Exception:
        log.exception("No se pudo borrar el archivo %s; queda huérfano", ruta)
