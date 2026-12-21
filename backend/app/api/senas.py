"""Señas: el cliente deja plata para reservar un vehículo (docs, sección 9).

- Registrar una seña pasa el vehículo a señado. Hay una sola seña vigente por vehículo
  (lo garantiza un índice único de la base).
- Mientras está vigente, el vehículo solo se presupuesta al cliente que señó, con la
  seña descontada (ver presupuestos).
- Se cierra como devuelta o perdida (el vehículo vuelve a disponible) o como aplicada,
  cuando se vende (paso 4).

Permisos: el dueño ve y cierra todas; el vendedor, solo las suyas, y solo seña a sus
clientes. Una seña ajena responde 404.
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import Select, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.clientes import obtener_cliente
from app.api.deps import DB, UsuarioActual
from app.api.nombres import nombre_cliente, nombre_vehiculo, precargar
from app.core.fechas import hoy
from app.models import Presupuesto, Sena, Usuario, Vehiculo
from app.models.enums import EstadoPresupuesto, EstadoSena, EstadoVehiculo, Rol
from app.schemas.sena import SenaCrear, SenaSalida

router = APIRouter(prefix="/senas", tags=["señas"])

# Igual que lo que se presupuesta. Señado, vendido o retirado, no.
ESTADOS_SENABLES = {EstadoVehiculo.DISPONIBLE, EstadoVehiculo.EN_PREPARACION}


def visibles(usuario: Usuario) -> Select[tuple[Sena]]:
    consulta = select(Sena)
    if usuario.rol != Rol.DUENO:
        consulta = consulta.where(Sena.usuario_id == usuario.id)
    return consulta


def salida(db: Session, sena: Sena, dia: date | None = None) -> SenaSalida:
    resultado = SenaSalida.model_validate(
        {
            **{c: getattr(sena, c) for c in SenaSalida.model_fields if hasattr(sena, c)},
            "cliente_nombre": nombre_cliente(db, sena.cliente_id),
            "vehiculo_nombre": nombre_vehiculo(db, sena.vehiculo_id),
        }
    )
    resultado.vencida = sena.estado == EstadoSena.VIGENTE and sena.fecha_vencimiento < (
        dia or hoy()
    )
    return resultado


def sena_vigente(db: Session, vehiculo_id: uuid.UUID) -> Sena | None:
    """La seña vigente del vehículo, la haya registrado quien sea (como mucho hay una)."""
    return db.scalar(
        select(Sena).where(Sena.vehiculo_id == vehiculo_id, Sena.estado == EstadoSena.VIGENTE)
    )


def _obtener(db: Session, usuario: Usuario, sena_id: uuid.UUID) -> Sena:
    sena = db.scalar(visibles(usuario).where(Sena.id == sena_id))
    if sena is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Seña no encontrada")
    return sena


@router.get("", response_model=list[SenaSalida])
def listar(
    db: DB,
    usuario: UsuarioActual,
    vehiculo_id: uuid.UUID | None = None,
    cliente_id: uuid.UUID | None = None,
    estado: EstadoSena | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desde: Annotated[int, Query(ge=0)] = 0,
):
    consulta = visibles(usuario)
    if vehiculo_id is not None:
        consulta = consulta.where(Sena.vehiculo_id == vehiculo_id)
    if cliente_id is not None:
        consulta = consulta.where(Sena.cliente_id == cliente_id)
    if estado is not None:
        consulta = consulta.where(Sena.estado == estado)
    consulta = consulta.order_by(Sena.creado_en.desc(), Sena.id).offset(desde).limit(limite)
    senas = list(db.scalars(consulta))
    precargar(db, senas)
    return [salida(db, s) for s in senas]


@router.get("/{sena_id}", response_model=SenaSalida)
def ver(sena_id: uuid.UUID, db: DB, usuario: UsuarioActual):
    return salida(db, _obtener(db, usuario, sena_id))


@router.post("", response_model=SenaSalida, status_code=status.HTTP_201_CREATED)
def crear(datos: SenaCrear, db: DB, usuario: UsuarioActual) -> SenaSalida:
    cliente = obtener_cliente(db, usuario, datos.cliente_id)  # el vendedor, solo los suyos
    # Bloquea la fila: dos señas al mismo tiempo sobre el mismo auto esperan su turno.
    vehiculo = db.get(Vehiculo, datos.vehiculo_id, with_for_update=True)
    if vehiculo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vehículo no encontrado")
    if vehiculo.estado not in ESTADOS_SENABLES:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Un vehículo {vehiculo.estado.value} no se puede señar"
        )
    sena = Sena(
        agencia_id=usuario.agencia_id,
        vehiculo_id=vehiculo.id,
        cliente_id=cliente.id,
        usuario_id=usuario.id,
        monto=datos.monto,
        moneda=datos.moneda,
        fecha=hoy(),
        vencimiento_dias=datos.vencimiento_dias,
    )
    vehiculo.estado = EstadoVehiculo.SENADO
    db.add(sena)
    try:
        db.commit()
    except IntegrityError as error:
        # La última defensa: el índice único de una seña vigente por vehículo.
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "El vehículo ya tiene una seña vigente"
        ) from error
    db.refresh(sena)  # trae la fecha de vencimiento que calcula la base
    return salida(db, sena)


def _cerrar(db: Session, usuario: Usuario, sena_id: uuid.UUID, estado: EstadoSena) -> SenaSalida:
    sena = _obtener(db, usuario, sena_id)
    if sena.estado != EstadoSena.VIGENTE:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"La seña ya está {sena.estado.value}: no se puede cerrar"
        )
    sena.estado = estado
    vehiculo = db.get(Vehiculo, sena.vehiculo_id)
    if vehiculo.estado == EstadoVehiculo.SENADO:
        vehiculo.estado = EstadoVehiculo.DISPONIBLE
    # Los presupuestos armados con esta seña descuentan plata que ya no está: no siguen.
    db.execute(
        update(Presupuesto)
        .where(Presupuesto.sena_id == sena.id, Presupuesto.estado == EstadoPresupuesto.VIGENTE)
        .values(estado=EstadoPresupuesto.RECHAZADO)
    )
    db.commit()
    return salida(db, sena)


@router.post("/{sena_id}/devolver", response_model=SenaSalida)
def devolver(sena_id: uuid.UUID, db: DB, usuario: UsuarioActual) -> SenaSalida:
    """La agencia le devolvió la plata al cliente. El vehículo vuelve a estar disponible."""
    return _cerrar(db, usuario, sena_id, EstadoSena.DEVUELTA)


@router.post("/{sena_id}/perder", response_model=SenaSalida)
def perder(sena_id: uuid.UUID, db: DB, usuario: UsuarioActual) -> SenaSalida:
    """El cliente desistió y la agencia se queda con la seña. El vehículo vuelve a estar
    disponible."""
    return _cerrar(db, usuario, sena_id, EstadoSena.PERDIDA)
