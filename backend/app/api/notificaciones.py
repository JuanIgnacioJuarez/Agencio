"""Notificaciones: avisos al dueño sobre el stock.

Hay cuatro (docs, "Roles y permisos", y bloque de producto, paso 5):
- Costo pendiente: un vehículo propio (compra o permuta) quedó sin costo. Se marca
  leída sola cuando se carga el costo, se archiva o pasa a consignación.
- Cambio de precio hecho por un vendedor.
- Acuerdo pendiente: un vehículo en consignación todavía no tiene acuerdo. Se marca
  leída sola cuando el dueño carga el acuerdo, se archiva o deja de ser consignación.
- Permuta pendiente: en la venta de un consignado, falta decidir si la permuta queda
  para la agencia o para el consignante. Se marca leída sola cuando se decide.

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
    db: Session,
    agencia_id: uuid.UUID,
    tipo: TipoNotificacion,
    vehiculo_id: uuid.UUID | None,
    mensaje: str,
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


def resolver_aviso(db: Session, vehiculo_id: uuid.UUID, tipo: TipoNotificacion) -> None:
    """Lo que se avisaba ya se resolvió: esos avisos del vehículo quedan leídos."""
    db.execute(
        update(Notificacion)
        .where(
            Notificacion.vehiculo_id == vehiculo_id,
            Notificacion.tipo == tipo,
            Notificacion.leida.is_(False),
        )
        .values(leida=True)
    )


def resolver_costo_pendiente(db: Session, vehiculo_id: uuid.UUID) -> None:
    resolver_aviso(db, vehiculo_id, TipoNotificacion.COSTO_PENDIENTE)


def avisar_acuerdo_pendiente(db: Session, usuario: Usuario, vehiculo: Vehiculo) -> None:
    notificar_duenos(
        db,
        usuario.agencia_id,
        TipoNotificacion.ACUERDO_PENDIENTE,
        vehiculo.id,
        f"Falta cargar el acuerdo de consignación del {nombre_vehiculo(vehiculo)}"
        f" (lo cargó {usuario.nombre}). Sin acuerdo no se puede vender.",
    )


def avisar_importacion(db: Session, usuario: Usuario, vehiculos: list[Vehiculo]) -> None:
    """Un solo aviso por tipo, no uno por vehículo: una importación puede traer cientos."""
    sin_costo = sum(necesita_costo(v) for v in vehiculos)
    if sin_costo:
        notificar_duenos(
            db,
            usuario.agencia_id,
            TipoNotificacion.COSTO_PENDIENTE,
            None,
            f"De los vehículos que importaste, falta cargar el costo de {sin_costo}.",
        )
    consignados = sum(v.origen == Origen.CONSIGNACION for v in vehiculos)
    if consignados:
        notificar_duenos(
            db,
            usuario.agencia_id,
            TipoNotificacion.ACUERDO_PENDIENTE,
            None,
            f"De los vehículos que importaste, falta cargar el acuerdo de consignación de"
            f" {consignados}. Sin acuerdo no se pueden vender.",
        )


def avisar_permuta_pendiente(db: Session, usuario: Usuario, vehiculo: Vehiculo) -> None:
    notificar_duenos(
        db,
        usuario.agencia_id,
        TipoNotificacion.PERMUTA_PENDIENTE,
        vehiculo.id,
        f"{usuario.nombre} vendió el {nombre_vehiculo(vehiculo)}, que está en consignación, con"
        " una permuta: decidí si queda para la agencia o para el consignante.",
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
