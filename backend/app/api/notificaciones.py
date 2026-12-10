"""Notificaciones: avisos al dueño sobre el stock.

Hoy hay dos (docs, "Roles y permisos"):
- Costo pendiente: un vehículo propio (compra o permuta) quedó sin costo. Se marca
  leída sola cuando se carga el costo, se archiva o pasa a consignación.
- Cambio de precio hecho por un vendedor.

Cada usuario ve solo las suyas. Las crean las operaciones (vehículos), nunca el cliente.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import DB, UsuarioActual
from app.core.formato import monto
from app.models import Notificacion, Usuario, Vehiculo
from app.models.enums import Origen, Rol, TipoNotificacion
from app.schemas.notificacion import NotificacionSalida, ResumenNotificaciones

router = APIRouter(prefix="/notificaciones", tags=["notificaciones"])


# --- Para las operaciones -------------------------------------------------------------


def nombre_vehiculo(vehiculo: Vehiculo) -> str:
    return f"{vehiculo.marca} {vehiculo.modelo} {vehiculo.anio}"


def notificar_duenos(
    db: Session, agencia_id: uuid.UUID, tipo: TipoNotificacion, vehiculo_id: uuid.UUID, mensaje: str
) -> None:
    """Una notificación para cada dueño activo. Se guarda con el commit de la operación."""
    duenos = db.scalars(select(Usuario.id).where(Usuario.rol == Rol.DUENO, Usuario.activo))
    for dueno_id in duenos:
        db.add(
            Notificacion(
                agencia_id=agencia_id,
                usuario_id=dueno_id,
                tipo=tipo,
                vehiculo_id=vehiculo_id,
                mensaje=mensaje,
            )
        )


def necesita_costo(vehiculo: Vehiculo) -> bool:
    """En consignación no hay costo: el vehículo no es de la agencia."""
    return vehiculo.origen != Origen.CONSIGNACION and vehiculo.costo is None


def avisar_costo_pendiente(db: Session, usuario: Usuario, vehiculo: Vehiculo) -> None:
    notificar_duenos(
        db,
        usuario.agencia_id,
        TipoNotificacion.COSTO_PENDIENTE,
        vehiculo.id,
        f"Falta cargar el costo del {nombre_vehiculo(vehiculo)} (lo cargó {usuario.nombre}).",
    )


def resolver_costo_pendiente(db: Session, vehiculo_id: uuid.UUID) -> None:
    """Ya no falta el costo: los avisos pendientes de ese vehículo quedan leídos."""
    db.execute(
        update(Notificacion)
        .where(
            Notificacion.vehiculo_id == vehiculo_id,
            Notificacion.tipo == TipoNotificacion.COSTO_PENDIENTE,
            Notificacion.leida.is_(False),
        )
        .values(leida=True)
    )


def avisar_cambio_de_precio(
    db: Session, usuario: Usuario, vehiculo: Vehiculo, antes: str, despues: str
) -> None:
    notificar_duenos(
        db,
        usuario.agencia_id,
        TipoNotificacion.CAMBIO_PRECIO,
        vehiculo.id,
        f"{usuario.nombre} cambió el precio del {nombre_vehiculo(vehiculo)}: {antes} → {despues}.",
    )


def precio_legible(vehiculo: Vehiculo) -> str:
    return monto(vehiculo.precio, vehiculo.moneda_precio)


# --- Endpoints ------------------------------------------------------------------------


def _propias(usuario: Usuario):
    return select(Notificacion).where(Notificacion.usuario_id == usuario.id)


@router.get("", response_model=list[NotificacionSalida])
def listar(
    db: DB,
    usuario: UsuarioActual,
    solo_no_leidas: bool = False,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desde: Annotated[int, Query(ge=0)] = 0,
):
    consulta = _propias(usuario)
    if solo_no_leidas:
        consulta = consulta.where(Notificacion.leida.is_(False))
    consulta = consulta.order_by(Notificacion.creado_en.desc(), Notificacion.id)
    return db.scalars(consulta.offset(desde).limit(limite)).all()


@router.get("/resumen", response_model=ResumenNotificaciones)
def resumen(db: DB, usuario: UsuarioActual) -> ResumenNotificaciones:
    no_leidas = db.scalar(
        select(func.count()).where(
            Notificacion.usuario_id == usuario.id, Notificacion.leida.is_(False)
        )
    )
    return ResumenNotificaciones(no_leidas=no_leidas)


@router.post("/{notificacion_id}/leida", status_code=status.HTTP_204_NO_CONTENT)
def marcar_leida(notificacion_id: uuid.UUID, db: DB, usuario: UsuarioActual) -> None:
    notificacion = db.scalar(_propias(usuario).where(Notificacion.id == notificacion_id))
    if notificacion is None:  # no existe o es de otro usuario
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notificación no encontrada")
    notificacion.leida = True
    db.commit()


@router.post("/leidas", status_code=status.HTTP_204_NO_CONTENT)
def marcar_todas_leidas(db: DB, usuario: UsuarioActual) -> None:
    db.execute(
        update(Notificacion)
        .where(Notificacion.usuario_id == usuario.id, Notificacion.leida.is_(False))
        .values(leida=True)
    )
    db.commit()
