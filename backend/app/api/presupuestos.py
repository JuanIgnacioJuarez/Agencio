"""Presupuestos: la oferta de un vehículo a un cliente.

Permisos (docs, "Roles y permisos"): el dueño ve todos; el vendedor, solo los suyos, y
solo puede presupuestar a sus clientes. Lo usan también las herramientas del asistente,
así las reglas están en un solo lugar.
"""

import secrets
import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import Select, select

from app.api.clientes import obtener_cliente
from app.api.deps import DB, UsuarioActual
from app.api.vehiculos import obtener_vehiculo
from app.core.fechas import hoy
from app.models import Presupuesto, Usuario
from app.models.enums import EstadoPresupuesto, EstadoVehiculo, Rol
from app.schemas.presupuesto import PresupuestoCrear, PresupuestoSalida

router = APIRouter(prefix="/presupuestos", tags=["presupuestos"])

# Señado: solo se presupuesta al cliente que señó (llega con las señas). Vendido y
# retirado: no se venden.
ESTADOS_PRESUPUESTABLES = {EstadoVehiculo.DISPONIBLE, EstadoVehiculo.EN_PREPARACION}


def visibles(usuario: Usuario) -> Select[tuple[Presupuesto]]:
    consulta = select(Presupuesto)
    if usuario.rol != Rol.DUENO:
        consulta = consulta.where(Presupuesto.usuario_id == usuario.id)
    return consulta


def salida(presupuesto: Presupuesto, dia: date | None = None) -> PresupuestoSalida:
    """Un presupuesto vigente cuya fecha pasó se muestra vencido, sin esperar a un proceso."""
    resultado = PresupuestoSalida.model_validate(presupuesto)
    if resultado.estado == EstadoPresupuesto.VIGENTE and resultado.fecha_vencimiento < (
        dia or hoy()
    ):
        resultado.estado = EstadoPresupuesto.VENCIDO
    return resultado


@router.get("", response_model=list[PresupuestoSalida])
def listar(
    db: DB,
    usuario: UsuarioActual,
    vehiculo_id: uuid.UUID | None = None,
    cliente_id: uuid.UUID | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desde: Annotated[int, Query(ge=0)] = 0,
):
    consulta = visibles(usuario)
    if vehiculo_id is not None:
        consulta = consulta.where(Presupuesto.vehiculo_id == vehiculo_id)
    if cliente_id is not None:
        consulta = consulta.where(Presupuesto.cliente_id == cliente_id)
    consulta = consulta.order_by(Presupuesto.creado_en.desc(), Presupuesto.id)
    return [salida(p) for p in db.scalars(consulta.offset(desde).limit(limite))]


@router.get("/{presupuesto_id}", response_model=PresupuestoSalida)
def ver(presupuesto_id: uuid.UUID, db: DB, usuario: UsuarioActual):
    presupuesto = db.scalar(visibles(usuario).where(Presupuesto.id == presupuesto_id))
    if presupuesto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Presupuesto no encontrado")
    return salida(presupuesto)


@router.post("", response_model=PresupuestoSalida, status_code=status.HTTP_201_CREATED)
def crear(datos: PresupuestoCrear, db: DB, usuario: UsuarioActual) -> PresupuestoSalida:
    cliente = obtener_cliente(db, usuario, datos.cliente_id)  # el vendedor, solo los suyos
    vehiculo = obtener_vehiculo(db, datos.vehiculo_id)
    if vehiculo.estado not in ESTADOS_PRESUPUESTABLES:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Un vehículo {vehiculo.estado.value} no se puede presupuestar",
        )
    presupuesto = Presupuesto(
        agencia_id=usuario.agencia_id,
        sucursal_id=vehiculo.sucursal_id,
        vehiculo_id=vehiculo.id,
        cliente_id=cliente.id,
        usuario_id=usuario.id,
        precio=datos.precio if datos.precio is not None else vehiculo.precio,
        moneda=datos.moneda or vehiculo.moneda_precio,
        validez_dias=datos.validez_dias,
        fecha_emision=hoy(),
        observaciones=datos.observaciones,
        token_publico=secrets.token_urlsafe(32),
    )
    db.add(presupuesto)
    db.commit()
    db.refresh(presupuesto)  # trae la fecha de vencimiento que calcula la base
    return salida(presupuesto)
