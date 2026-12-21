"""Consignaciones: la agencia vende un vehículo que no es suyo (docs, sección 9).

- El acuerdo es por porcentaje, monto fijo o precio pactado, sin plazo. Se puede cambiar
  mientras está vigente; cada cambio queda en CambioConsignacion.
- Sin acuerdo, el vehículo no se vende (lo revisa la venta).
- Liquidación al consignante = lo que le corresponde según el acuerdo, menos el valor de
  la permuta si se la quedó él. La calcula Agencio; el dueño la confirma.
- Si el dueño retira el vehículo sin venderse, pasa a retirado.

Permisos: todo esto es solo del dueño. El vendedor ve que el vehículo está en
consignación (su origen) y su precio de venta, nada del acuerdo.
"""

import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.clientes import obtener_cliente
from app.api.deps import DB, Dueno
from app.api.nombres import nombre_cliente, nombre_vehiculo, precargar
from app.api.notificaciones import resolver_aviso
from app.api.vehiculos import obtener_vehiculo
from app.core.dinero import CENTAVO, FaltaCotizacion, convertir
from app.core.fechas import hoy
from app.models import (
    CambioConsignacion,
    Consignacion,
    PagoVenta,
    Presupuesto,
    Usuario,
    Vehiculo,
    Venta,
)
from app.models.enums import (
    DestinoPermuta,
    EstadoConsignacion,
    EstadoPresupuesto,
    EstadoVehiculo,
    EstadoVenta,
    Moneda,
    Origen,
    TipoAcuerdo,
    TipoNotificacion,
    TipoPago,
)
from app.schemas.consignacion import (
    CambioConsignacionSalida,
    ConsignacionCambiar,
    ConsignacionCrear,
    ConsignacionSalida,
    Liquidar,
)

router = APIRouter(prefix="/consignaciones", tags=["consignaciones"])

# Un vehículo señado tiene un cliente esperando: primero se cierra la seña.
ESTADOS_RETIRABLES = {EstadoVehiculo.DISPONIBLE, EstadoVehiculo.EN_PREPARACION}


# --- Cuentas ---------------------------------------------------------------------------


class LiquidacionPendiente(Exception):
    """Todavía no se puede calcular la liquidación. El mensaje dice por qué."""


def comision(
    consignacion: Consignacion, precio: Decimal, moneda: Moneda, cotizacion_usd: Decimal | None
) -> Decimal:
    """Lo que gana la agencia con la venta, según el acuerdo (docs, cálculo de la ganancia).

    Lanza FaltaCotizacion si el acuerdo está en otra moneda y no hay cotización.
    """
    valor = consignacion.valor_acuerdo
    if consignacion.tipo_acuerdo == TipoAcuerdo.PORCENTAJE:
        return (precio * valor / 100).quantize(CENTAVO)
    valor = convertir(valor, consignacion.moneda, moneda, cotizacion_usd)
    if consignacion.tipo_acuerdo == TipoAcuerdo.MONTO_FIJO:
        return valor
    return precio - valor  # precio pactado: la agencia se queda con lo que supere al pactado


def venta_confirmada(db: Session, vehiculo_id: uuid.UUID) -> Venta | None:
    return db.scalar(
        select(Venta).where(
            Venta.vehiculo_id == vehiculo_id, Venta.estado == EstadoVenta.CONFIRMADA
        )
    )


def calcular_liquidacion(
    db: Session, consignacion: Consignacion, cotizacion_usd: Decimal | None = None
) -> tuple[Decimal, Moneda]:
    """Lo que le corresponde al consignante, en la moneda de la venta.

    Su parte del precio según el acuerdo, menos las permutas que se quedó él. Lanza
    LiquidacionPendiente o FaltaCotizacion si todavía no se puede calcular.
    """
    venta = venta_confirmada(db, consignacion.vehiculo_id)
    if venta is None:
        raise LiquidacionPendiente("El vehículo no tiene una venta confirmada")
    permutas = list(
        db.scalars(
            select(PagoVenta).where(
                PagoVenta.venta_id == venta.id, PagoVenta.tipo == TipoPago.PERMUTA
            )
        )
    )
    if any(p.destino_permuta is None for p in permutas):
        raise LiquidacionPendiente(
            "Falta decidir si la permuta queda para la agencia o para el consignante"
        )
    cotizacion = cotizacion_usd or venta.cotizacion_usd
    precio, moneda = venta.precio_final, venta.moneda
    parte = precio - comision(consignacion, precio, moneda, cotizacion)
    for p in permutas:
        if p.destino_permuta == DestinoPermuta.CONSIGNANTE:
            parte -= convertir(p.monto, p.moneda, moneda, cotizacion)
    return parte, moneda


# --- Lectura ---------------------------------------------------------------------------


def salida(db: Session, consignacion: Consignacion) -> ConsignacionSalida:
    resultado = ConsignacionSalida.model_validate(
        {
            **{
                c: getattr(consignacion, c)
                for c in ConsignacionSalida.model_fields
                if hasattr(consignacion, c)
            },
            "consignante_nombre": nombre_cliente(db, consignacion.consignante_id),
            "vehiculo_nombre": nombre_vehiculo(db, consignacion.vehiculo_id),
        }
    )
    if consignacion.estado == EstadoConsignacion.VENDIDA and not consignacion.liquidado:
        try:
            resultado.a_liquidar, resultado.moneda_a_liquidar = calcular_liquidacion(
                db, consignacion
            )
        except LiquidacionPendiente as motivo:
            resultado.liquidacion_pendiente = str(motivo)
        except FaltaCotizacion:
            resultado.falta_cotizacion = True
            resultado.liquidacion_pendiente = (
                "Hay montos en pesos y en dólares: cargá la cotización al liquidar"
            )
    return resultado


def obtener_consignacion(db: Session, consignacion_id: uuid.UUID) -> Consignacion:
    consignacion = db.get(Consignacion, consignacion_id)  # con RLS, una ajena no existe
    if consignacion is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Consignación no encontrada")
    return consignacion


def consignacion_del_vehiculo(db: Session, vehiculo_id: uuid.UUID) -> Consignacion | None:
    return db.scalar(select(Consignacion).where(Consignacion.vehiculo_id == vehiculo_id))


@router.get("", response_model=list[ConsignacionSalida])
def listar(
    db: DB,
    _: Dueno,
    estado: EstadoConsignacion | None = None,
    liquidado: bool | None = None,
    consignante_id: uuid.UUID | None = None,
    vehiculo_id: uuid.UUID | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desde: Annotated[int, Query(ge=0)] = 0,
):
    consulta = select(Consignacion)
    filtros = {
        Consignacion.estado: estado,
        Consignacion.liquidado: liquidado,
        Consignacion.consignante_id: consignante_id,
        Consignacion.vehiculo_id: vehiculo_id,
    }
    for columna, valor in filtros.items():
        if valor is not None:
            consulta = consulta.where(columna == valor)
    consulta = consulta.order_by(Consignacion.creado_en.desc(), Consignacion.id)
    consignaciones = list(db.scalars(consulta.offset(desde).limit(limite)))
    precargar(db, consignaciones, cliente="consignante_id", usuario=None)
    return [salida(db, c) for c in consignaciones]


@router.get("/{consignacion_id}", response_model=ConsignacionSalida)
def ver(consignacion_id: uuid.UUID, db: DB, _: Dueno):
    return salida(db, obtener_consignacion(db, consignacion_id))


@router.get("/{consignacion_id}/cambios", response_model=list[CambioConsignacionSalida])
def historial(consignacion_id: uuid.UUID, db: DB, _: Dueno):
    obtener_consignacion(db, consignacion_id)
    filas = db.execute(
        select(CambioConsignacion, Usuario.nombre)
        .join(Usuario, Usuario.id == CambioConsignacion.usuario_id)
        .where(CambioConsignacion.consignacion_id == consignacion_id)
        .order_by(CambioConsignacion.creado_en.desc(), CambioConsignacion.id)
    )
    return [
        CambioConsignacionSalida(
            **{
                campo: getattr(cambio, campo)
                for campo in CambioConsignacionSalida.model_fields
                if campo != "usuario_nombre"
            },
            usuario_nombre=nombre,
        )
        for cambio, nombre in filas
    ]


# --- Escritura -------------------------------------------------------------------------


def _conflicto(mensaje: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, mensaje)


@router.post("", response_model=ConsignacionSalida, status_code=status.HTTP_201_CREATED)
def crear(datos: ConsignacionCrear, db: DB, dueno: Dueno) -> ConsignacionSalida:
    vehiculo = obtener_vehiculo(db, datos.vehiculo_id)
    if vehiculo.origen != Origen.CONSIGNACION:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "El vehículo no está cargado en consignación: cambiale el origen primero",
        )
    if vehiculo.estado in {EstadoVehiculo.VENDIDO, EstadoVehiculo.RETIRADO}:
        raise _conflicto(f"Un vehículo {vehiculo.estado.value} no se puede consignar")
    consignante = obtener_cliente(db, dueno, datos.consignante_id)
    fecha = datos.fecha_inicio or hoy()
    if fecha > hoy():
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "La fecha de inicio no puede ser futura"
        )
    consignacion = Consignacion(
        agencia_id=dueno.agencia_id,
        vehiculo_id=vehiculo.id,
        consignante_id=consignante.id,
        tipo_acuerdo=datos.tipo_acuerdo,
        valor_acuerdo=datos.valor_acuerdo,
        moneda=datos.moneda,
        fecha_inicio=fecha,
    )
    db.add(consignacion)
    resolver_aviso(db, vehiculo.id, TipoNotificacion.ACUERDO_PENDIENTE)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise _conflicto("El vehículo ya tiene una consignación") from error
    db.refresh(consignacion)
    return salida(db, consignacion)


@router.patch("/{consignacion_id}", response_model=ConsignacionSalida)
def cambiar(
    consignacion_id: uuid.UUID, datos: ConsignacionCambiar, db: DB, dueno: Dueno
) -> ConsignacionSalida:
    """Cambia el acuerdo, hacia arriba o hacia abajo. Solo mientras está vigente."""
    consignacion = obtener_consignacion(db, consignacion_id)
    if consignacion.estado != EstadoConsignacion.VIGENTE:
        raise _conflicto(f"La consignación está {consignacion.estado.value}: ya no se cambia")
    antes = (consignacion.tipo_acuerdo, consignacion.valor_acuerdo, consignacion.moneda)
    despues = (datos.tipo_acuerdo, datos.valor_acuerdo, datos.moneda)
    if antes == despues:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "El acuerdo nuevo es igual al vigente"
        )
    db.add(
        CambioConsignacion(
            agencia_id=dueno.agencia_id,
            consignacion_id=consignacion.id,
            usuario_id=dueno.id,
            tipo_acuerdo_anterior=antes[0],
            valor_anterior=antes[1],
            moneda_anterior=antes[2],
            tipo_acuerdo_nuevo=datos.tipo_acuerdo,
            valor_nuevo=datos.valor_acuerdo,
            moneda_nueva=datos.moneda,
            fecha=hoy(),
            motivo=datos.motivo,
        )
    )
    consignacion.tipo_acuerdo, consignacion.valor_acuerdo, consignacion.moneda = despues
    db.commit()
    return salida(db, consignacion)


@router.post("/{consignacion_id}/liquidar", response_model=ConsignacionSalida)
def liquidar(consignacion_id: uuid.UUID, datos: Liquidar, db: DB, _: Dueno) -> ConsignacionSalida:
    """Registra que se le pagó al consignante lo que le corresponde (calculado)."""
    consignacion = obtener_consignacion(db, consignacion_id)
    if consignacion.estado != EstadoConsignacion.VENDIDA:
        raise _conflicto("Solo se liquida una consignación vendida")
    if consignacion.liquidado:
        raise _conflicto("La consignación ya está liquidada")
    try:
        monto, moneda = calcular_liquidacion(db, consignacion, datos.cotizacion_usd)
    except LiquidacionPendiente as motivo:
        raise _conflicto(str(motivo)) from motivo
    except FaltaCotizacion as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    consignacion.liquidado = True
    consignacion.fecha_liquidacion = hoy()
    consignacion.monto_liquidado = monto
    consignacion.moneda_liquidacion = moneda
    db.commit()
    return salida(db, consignacion)


@router.post("/{consignacion_id}/retirar", response_model=ConsignacionSalida)
def retirar(consignacion_id: uuid.UUID, db: DB, _: Dueno) -> ConsignacionSalida:
    """El consignante se lleva el vehículo sin venderse: pasa a retirado."""
    consignacion = obtener_consignacion(db, consignacion_id)
    if consignacion.estado != EstadoConsignacion.VIGENTE:
        raise _conflicto(f"La consignación ya está {consignacion.estado.value}")
    vehiculo = db.get(Vehiculo, consignacion.vehiculo_id, with_for_update=True)
    if vehiculo.estado not in ESTADOS_RETIRABLES:
        raise _conflicto(
            f"El vehículo está {vehiculo.estado.value}: cerrá la seña antes de retirarlo"
        )
    vehiculo.estado = EstadoVehiculo.RETIRADO
    consignacion.estado = EstadoConsignacion.RETIRADA
    # Ya no está a la venta: los presupuestos vigentes no siguen.
    db.execute(
        update(Presupuesto)
        .where(
            Presupuesto.vehiculo_id == vehiculo.id,
            Presupuesto.estado == EstadoPresupuesto.VIGENTE,
        )
        .values(estado=EstadoPresupuesto.RECHAZADO)
    )
    db.commit()
    return salida(db, consignacion)
