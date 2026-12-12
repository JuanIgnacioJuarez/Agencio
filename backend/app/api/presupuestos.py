"""Presupuestos: la oferta de un vehículo a un cliente.

Permisos (docs, "Roles y permisos"): el dueño ve todos; el vendedor, solo los suyos, y
solo puede presupuestar a sus clientes. Lo usan también las herramientas del asistente,
así las reglas están en un solo lugar.

Reglas (docs, sección 9):
- Un vehículo señado solo se presupuesta al cliente que señó, y la seña se descuenta.
- La forma de pago es opcional; si se detalla, las líneas (con la seña) suman el precio.
- Con montos en pesos y en dólares hace falta la cotización del dólar.
"""

import secrets
import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.api.clientes import obtener_cliente
from app.api.deps import DB, UsuarioActual
from app.api.senas import sena_vigente
from app.api.vehiculos import obtener_vehiculo
from app.core.dinero import FaltaCotizacion, convertir, cubre
from app.core.fechas import hoy
from app.models import PagoPresupuesto, Presupuesto, Sena, Usuario, Vehiculo
from app.models.enums import EstadoPresupuesto, EstadoVehiculo, Rol, TipoPago
from app.schemas.presupuesto import (
    PagoSalida,
    PresupuestoCrear,
    PresupuestoSalida,
    SenaDescontada,
)

router = APIRouter(prefix="/presupuestos", tags=["presupuestos"])

# Señado: solo al cliente que señó (se revisa aparte). Vendido y retirado: no se venden.
ESTADOS_PRESUPUESTABLES = {
    EstadoVehiculo.DISPONIBLE,
    EstadoVehiculo.EN_PREPARACION,
    EstadoVehiculo.SENADO,
}


def visibles(usuario: Usuario) -> Select[tuple[Presupuesto]]:
    consulta = select(Presupuesto)
    if usuario.rol != Rol.DUENO:
        consulta = consulta.where(Presupuesto.usuario_id == usuario.id)
    return consulta


def esta_vencido(presupuesto: Presupuesto, dia: date | None = None) -> bool:
    """Un vigente cuya fecha pasó se muestra vencido, sin esperar a un proceso."""
    return presupuesto.estado == EstadoPresupuesto.VIGENTE and presupuesto.fecha_vencimiento < (
        dia or hoy()
    )


def salida(db: Session, presupuesto: Presupuesto, dia: date | None = None) -> PresupuestoSalida:
    sena = db.get(Sena, presupuesto.sena_id) if presupuesto.sena_id else None
    pagos = db.scalars(
        select(PagoPresupuesto)
        .where(PagoPresupuesto.presupuesto_id == presupuesto.id)
        .order_by(PagoPresupuesto.orden)
    )
    saldo = presupuesto.precio
    if sena is not None:
        saldo -= convertir(sena.monto, sena.moneda, presupuesto.moneda, presupuesto.cotizacion_usd)
    datos = {
        campo: getattr(presupuesto, campo)
        for campo in PresupuestoSalida.model_fields
        if campo not in {"sena", "pagos", "saldo"}
    }
    resultado = PresupuestoSalida(
        **datos,
        sena=SenaDescontada(id=sena.id, monto=sena.monto, moneda=sena.moneda) if sena else None,
        pagos=[PagoSalida.model_validate(p) for p in pagos],
        saldo=saldo,
    )
    if esta_vencido(presupuesto, dia):
        resultado.estado = EstadoPresupuesto.VENCIDO
    return resultado


def obtener_presupuesto(db: Session, usuario: Usuario, presupuesto_id: uuid.UUID) -> Presupuesto:
    presupuesto = db.scalar(visibles(usuario).where(Presupuesto.id == presupuesto_id))
    if presupuesto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Presupuesto no encontrado")
    return presupuesto


def _no_procesable(mensaje: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, mensaje)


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
    return [salida(db, p) for p in db.scalars(consulta.offset(desde).limit(limite))]


@router.get("/{presupuesto_id}", response_model=PresupuestoSalida)
def ver(presupuesto_id: uuid.UUID, db: DB, usuario: UsuarioActual):
    return salida(db, obtener_presupuesto(db, usuario, presupuesto_id))


def _sena_del_cliente(db: Session, vehiculo: Vehiculo, cliente_id: uuid.UUID) -> Sena | None:
    """La seña que se descuenta: la vigente del vehículo, si es de este cliente."""
    if vehiculo.estado != EstadoVehiculo.SENADO:
        return None
    sena = sena_vigente(db, vehiculo.id)
    if sena is None or sena.cliente_id != cliente_id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "El vehículo está señado por otro cliente: solo se le presupuesta a quien señó",
        )
    return sena


@router.post("", response_model=PresupuestoSalida, status_code=status.HTTP_201_CREATED)
def crear(datos: PresupuestoCrear, db: DB, usuario: UsuarioActual) -> PresupuestoSalida:
    cliente = obtener_cliente(db, usuario, datos.cliente_id)  # el vendedor, solo los suyos
    vehiculo = obtener_vehiculo(db, datos.vehiculo_id)
    if vehiculo.estado not in ESTADOS_PRESUPUESTABLES:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Un vehículo {vehiculo.estado.value} no se puede presupuestar",
        )
    sena = _sena_del_cliente(db, vehiculo, cliente.id)
    precio = datos.precio if datos.precio is not None else vehiculo.precio
    moneda = datos.moneda or vehiculo.moneda_precio

    # La seña entra sola como línea de pago cuando se detalla la forma de pago.
    lineas = [(p.tipo, p.monto, p.moneda, p.detalle) for p in datos.pagos]
    if lineas and sena is not None:
        lineas.append((TipoPago.SENA, sena.monto, sena.moneda, "Seña"))
    montos = [(monto, moneda_linea) for _, monto, moneda_linea, _ in lineas]
    try:
        # Las dos cuentas convierten de moneda: sin cotización, avisan que falta.
        if sena is not None and (
            convertir(sena.monto, sena.moneda, moneda, datos.cotizacion_usd) > precio
        ):
            raise _no_procesable("La seña supera el precio del presupuesto")
        if lineas and not cubre(montos, precio, moneda, datos.cotizacion_usd):
            raise _no_procesable(
                "Las líneas de pago (con la seña) tienen que sumar el precio del presupuesto"
            )
    except FaltaCotizacion as error:
        raise _no_procesable(str(error)) from error

    presupuesto = Presupuesto(
        agencia_id=usuario.agencia_id,
        sucursal_id=vehiculo.sucursal_id,
        vehiculo_id=vehiculo.id,
        cliente_id=cliente.id,
        usuario_id=usuario.id,
        sena_id=sena.id if sena else None,
        precio=precio,
        moneda=moneda,
        cotizacion_usd=datos.cotizacion_usd,
        validez_dias=datos.validez_dias,
        fecha_emision=hoy(),
        observaciones=datos.observaciones,
        token_publico=secrets.token_urlsafe(32),
    )
    db.add(presupuesto)
    db.flush()  # trae el id para las líneas
    for orden, (tipo, monto, moneda_linea, detalle) in enumerate(lineas):
        db.add(
            PagoPresupuesto(
                agencia_id=usuario.agencia_id,
                presupuesto_id=presupuesto.id,
                orden=orden,
                tipo=tipo,
                monto=monto,
                moneda=moneda_linea,
                detalle=detalle,
            )
        )
    db.commit()
    db.refresh(presupuesto)  # trae la fecha de vencimiento que calcula la base
    return salida(db, presupuesto)


# --- Respuesta del cliente -------------------------------------------------------------


@router.post("/{presupuesto_id}/aceptar", response_model=PresupuestoSalida)
def aceptar(presupuesto_id: uuid.UUID, db: DB, usuario: UsuarioActual) -> PresupuestoSalida:
    """El cliente aceptó. No reserva el vehículo (eso lo hace la seña) ni lo vende."""
    presupuesto = obtener_presupuesto(db, usuario, presupuesto_id)
    if presupuesto.estado != EstadoPresupuesto.VIGENTE:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"El presupuesto ya está {presupuesto.estado.value}"
        )
    if esta_vencido(presupuesto):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "El presupuesto venció: armá uno nuevo con la fecha de hoy"
        )
    vehiculo = db.get(Vehiculo, presupuesto.vehiculo_id)
    if vehiculo.estado not in ESTADOS_PRESUPUESTABLES:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"El vehículo ya está {vehiculo.estado.value}"
        )
    if vehiculo.estado == EstadoVehiculo.SENADO:
        sena = sena_vigente(db, vehiculo.id)
        if sena is None or sena.id != presupuesto.sena_id:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "El vehículo está señado por otro cliente o con otra seña",
            )
    presupuesto.estado = EstadoPresupuesto.ACEPTADO
    db.commit()
    return salida(db, presupuesto)


@router.post("/{presupuesto_id}/rechazar", response_model=PresupuestoSalida)
def rechazar(presupuesto_id: uuid.UUID, db: DB, usuario: UsuarioActual) -> PresupuestoSalida:
    """El cliente no lo tomó. Se puede rechazar aunque ya haya vencido."""
    presupuesto = obtener_presupuesto(db, usuario, presupuesto_id)
    if presupuesto.estado != EstadoPresupuesto.VIGENTE:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"El presupuesto ya está {presupuesto.estado.value}"
        )
    presupuesto.estado = EstadoPresupuesto.RECHAZADO
    db.commit()
    return salida(db, presupuesto)
