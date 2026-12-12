"""Ventas: el vehículo se vende a un cliente, con pagos mixtos y permutas.

Permisos (docs, "Roles y permisos"): el dueño ve todas, con la ganancia, y es el único
que anula. El vendedor ve y carga solo las suyas, a sus clientes, sin ganancia.

Reglas (docs, sección 9 y decisiones 2 y 3):
- Se vende un vehículo disponible, en preparación o señado (este, solo a quien señó).
- Las líneas de pago, con la seña que entra sola, suman el precio final. Con montos en
  pesos y en dólares hace falta la cotización del dólar.
- Una permuta da de alta el vehículo que entra, con costo igual al valor que se le tomó.
- Todo en una transacción: o queda la venta completa o no queda nada.
"""

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import Select, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.clientes import obtener_cliente
from app.api.deps import DB, Dueno, UsuarioActual
from app.api.presupuestos import esta_vencido, obtener_presupuesto
from app.api.senas import sena_vigente
from app.core.dinero import FaltaCotizacion, convertir, cubre
from app.core.fechas import hoy
from app.models import PagoVenta, Presupuesto, Sena, Usuario, Vehiculo, Venta
from app.models.enums import (
    DestinoPermuta,
    EstadoPresupuesto,
    EstadoSena,
    EstadoVehiculo,
    EstadoVenta,
    Origen,
    Rol,
    TipoPago,
)
from app.schemas.venta import (
    PagoVentaLinea,
    PagoVentaSalida,
    VentaCrear,
    VentaDueno,
    VentaVendedor,
)

router = APIRouter(prefix="/ventas", tags=["ventas"])

ESTADOS_VENDIBLES = {
    EstadoVehiculo.DISPONIBLE,
    EstadoVehiculo.EN_PREPARACION,
    EstadoVehiculo.SENADO,
}
# Hasta cuántos días atrás se puede cargar una venta ya cerrada.
DIAS_HACIA_ATRAS = 60
# Un vehículo que entró en permuta y sigue así se archiva al anular la venta.
ESTADOS_PERMUTA_SIN_TOCAR = {EstadoVehiculo.DISPONIBLE, EstadoVehiculo.EN_PREPARACION}
VENTA_REPETIDA = "uq_venta_confirmada_por_vehiculo"


def visibles(usuario: Usuario) -> Select[tuple[Venta]]:
    consulta = select(Venta)
    if usuario.rol != Rol.DUENO:
        consulta = consulta.where(Venta.usuario_id == usuario.id)
    return consulta


def ganancia(venta: Venta, vehiculo: Vehiculo) -> Decimal | None:
    """Precio final menos costo (compra o permuta), en la moneda de la venta.

    Sin costo (pendiente o consignación) o sin cotización para convertirlo, no se sabe.
    Las consignaciones tienen su propia cuenta (paso 5).
    """
    if vehiculo.costo is None:
        return None
    try:
        costo = convertir(vehiculo.costo, vehiculo.moneda_costo, venta.moneda, venta.cotizacion_usd)
    except FaltaCotizacion:
        return None
    return venta.precio_final - costo


def salida(db: Session, usuario: Usuario, venta: Venta) -> VentaDueno | VentaVendedor:
    pagos = db.scalars(
        select(PagoVenta).where(PagoVenta.venta_id == venta.id).order_by(PagoVenta.orden)
    )
    datos = {
        campo: getattr(venta, campo) for campo in VentaVendedor.model_fields if campo != "pagos"
    }
    datos["pagos"] = [PagoVentaSalida.model_validate(p) for p in pagos]
    if usuario.rol != Rol.DUENO:
        return VentaVendedor(**datos)
    return VentaDueno(**datos, ganancia=ganancia(venta, db.get(Vehiculo, venta.vehiculo_id)))


def obtener_venta(db: Session, usuario: Usuario, venta_id: uuid.UUID) -> Venta:
    venta = db.scalar(visibles(usuario).where(Venta.id == venta_id))
    if venta is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Venta no encontrada")
    return venta


def _conflicto(mensaje: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, mensaje)


def _no_procesable(mensaje: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, mensaje)


@router.get("", response_model=list[VentaDueno] | list[VentaVendedor])
def listar(
    db: DB,
    usuario: UsuarioActual,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
    vehiculo_id: uuid.UUID | None = None,
    cliente_id: uuid.UUID | None = None,
    usuario_id: uuid.UUID | None = None,
    estado: EstadoVenta | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desde: Annotated[int, Query(ge=0)] = 0,
):
    consulta = visibles(usuario)
    filtros = {
        Venta.vehiculo_id: vehiculo_id,
        Venta.cliente_id: cliente_id,
        Venta.usuario_id: usuario_id,
        Venta.estado: estado,
    }
    for columna, valor in filtros.items():
        if valor is not None:
            consulta = consulta.where(columna == valor)
    if fecha_desde is not None:
        consulta = consulta.where(Venta.fecha >= fecha_desde)
    if fecha_hasta is not None:
        consulta = consulta.where(Venta.fecha <= fecha_hasta)
    consulta = consulta.order_by(Venta.fecha.desc(), Venta.creado_en.desc(), Venta.id)
    return [salida(db, usuario, v) for v in db.scalars(consulta.offset(desde).limit(limite))]


@router.get("/{venta_id}", response_model=VentaDueno | VentaVendedor)
def ver(venta_id: uuid.UUID, db: DB, usuario: UsuarioActual):
    return salida(db, usuario, obtener_venta(db, usuario, venta_id))


# --- Alta ------------------------------------------------------------------------------


def _vendedor(db: Session, usuario: Usuario, usuario_id: uuid.UUID | None) -> Usuario:
    """Quien queda como vendedor: el que carga, o a quien se la asigna el dueño."""
    if usuario_id is None or usuario_id == usuario.id:
        return usuario
    if usuario.rol != Rol.DUENO:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Solo el dueño puede asignar la venta a otro vendedor"
        )
    vendedor = db.get(Usuario, usuario_id)  # con RLS, uno de otra agencia no existe
    if vendedor is None or not vendedor.activo:
        raise _no_procesable("El vendedor no existe o está dado de baja")
    return vendedor


def _sena_a_aplicar(db: Session, vehiculo: Vehiculo, cliente_id: uuid.UUID) -> Sena | None:
    if vehiculo.estado != EstadoVehiculo.SENADO:
        return None
    sena = sena_vigente(db, vehiculo.id)
    if sena is None or sena.cliente_id != cliente_id:
        raise _conflicto("El vehículo está señado por otro cliente: solo se le vende a quien señó")
    return sena


def _presupuesto_de_la_venta(
    db: Session, usuario: Usuario, datos: VentaCrear
) -> Presupuesto | None:
    if datos.presupuesto_id is None:
        return None
    presupuesto = obtener_presupuesto(db, usuario, datos.presupuesto_id)
    if (presupuesto.vehiculo_id, presupuesto.cliente_id) != (datos.vehiculo_id, datos.cliente_id):
        raise _no_procesable("El presupuesto es de otro vehículo o de otro cliente")
    if presupuesto.estado not in {EstadoPresupuesto.VIGENTE, EstadoPresupuesto.ACEPTADO}:
        raise _conflicto(f"El presupuesto está {presupuesto.estado.value}")
    if esta_vencido(presupuesto):
        raise _conflicto("El presupuesto venció: cargá la venta sin él o armá uno nuevo")
    return presupuesto


def _restriccion(error: IntegrityError) -> str | None:
    return getattr(getattr(error.orig, "diag", None), "constraint_name", None)


def _validar_fecha(fecha: date) -> None:
    dia = hoy()
    if fecha > dia:
        raise _no_procesable("La fecha de la venta no puede ser futura")
    if fecha < dia - timedelta(days=DIAS_HACIA_ATRAS):
        raise _no_procesable(f"Solo se cargan ventas de los últimos {DIAS_HACIA_ATRAS} días")


def _guardar(
    db: Session,
    venta: Venta,
    vehiculo: Vehiculo,
    lineas: list[PagoVentaLinea],
    sena: Sena | None,
    presupuesto: Presupuesto | None,
) -> None:
    """Escribe la venta y todo lo que cambia con ella. El commit lo hace quien llama."""
    db.add(venta)
    db.flush()  # trae el id para las líneas
    pagos = []
    for linea in lineas:
        pago = PagoVenta(
            agencia_id=venta.agencia_id,
            venta_id=venta.id,
            tipo=linea.tipo,
            monto=linea.monto,
            moneda=linea.moneda,
            detalle=linea.detalle,
        )
        if linea.vehiculo is not None:
            entra = Vehiculo(
                agencia_id=venta.agencia_id,
                sucursal_id=venta.sucursal_id,
                origen=Origen.PERMUTA,
                # Su costo es el valor que se le tomó (docs, sección 9).
                costo=linea.monto,
                moneda_costo=linea.moneda,
                **linea.vehiculo.model_dump(),
            )
            db.add(entra)
            db.flush()  # trae el id del vehículo que entra
            pago.vehiculo_permuta_id = entra.id
            pago.destino_permuta = DestinoPermuta.AGENCIA
        pagos.append(pago)
    # La seña entra sola como línea de pago y queda aplicada.
    if sena is not None:
        pagos.append(
            PagoVenta(
                agencia_id=venta.agencia_id,
                venta_id=venta.id,
                tipo=TipoPago.SENA,
                monto=sena.monto,
                moneda=sena.moneda,
                detalle="Seña",
            )
        )
        sena.estado = EstadoSena.APLICADA
    for orden, pago in enumerate(pagos):
        pago.orden = orden
        db.add(pago)

    vehiculo.estado = EstadoVehiculo.VENDIDO
    if presupuesto is not None:
        presupuesto.estado = EstadoPresupuesto.ACEPTADO
    # El vehículo ya se vendió: los demás presupuestos vigentes no siguen.
    db.execute(
        update(Presupuesto)
        .where(
            Presupuesto.vehiculo_id == vehiculo.id,
            Presupuesto.estado == EstadoPresupuesto.VIGENTE,
        )
        .values(estado=EstadoPresupuesto.RECHAZADO)
    )


@router.post("", response_model=VentaDueno | VentaVendedor, status_code=status.HTTP_201_CREATED)
def crear(datos: VentaCrear, db: DB, usuario: UsuarioActual) -> VentaDueno | VentaVendedor:
    cliente = obtener_cliente(db, usuario, datos.cliente_id)  # el vendedor, solo los suyos
    vendedor = _vendedor(db, usuario, datos.usuario_id)
    # Bloquea la fila: una seña o una venta simultánea sobre el mismo auto esperan su turno.
    vehiculo = db.get(Vehiculo, datos.vehiculo_id, with_for_update=True)
    if vehiculo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vehículo no encontrado")
    if vehiculo.estado not in ESTADOS_VENDIBLES:
        raise _conflicto(f"Un vehículo {vehiculo.estado.value} no se puede vender")
    sena = _sena_a_aplicar(db, vehiculo, cliente.id)
    presupuesto = _presupuesto_de_la_venta(db, usuario, datos)
    fecha = datos.fecha or hoy()
    _validar_fecha(fecha)

    if datos.precio_final is not None:
        precio, moneda = datos.precio_final, datos.moneda
    elif presupuesto is not None:
        precio, moneda = presupuesto.precio, presupuesto.moneda
    else:
        precio, moneda = vehiculo.precio, vehiculo.moneda_precio
    if precio <= 0:
        raise _no_procesable("El vehículo no tiene precio: cargá el precio final")

    montos = [(p.monto, p.moneda) for p in datos.pagos]
    if sena is not None:
        montos.append((sena.monto, sena.moneda))
    try:
        if not cubre(montos, precio, moneda, datos.cotizacion_usd):
            raise _no_procesable(
                "Las líneas de pago (con la seña) tienen que sumar el precio final"
            )
    except FaltaCotizacion as error:
        raise _no_procesable(str(error)) from error

    venta = Venta(
        agencia_id=usuario.agencia_id,
        sucursal_id=vehiculo.sucursal_id,
        vehiculo_id=vehiculo.id,
        cliente_id=cliente.id,
        usuario_id=vendedor.id,
        presupuesto_id=presupuesto.id if presupuesto else None,
        sena_id=sena.id if sena else None,
        precio_final=precio,
        moneda=moneda,
        cotizacion_usd=datos.cotizacion_usd,
        fecha=fecha,
    )
    try:
        _guardar(db, venta, vehiculo, datos.pagos, sena, presupuesto)
        db.commit()  # todo o nada
    except IntegrityError as error:
        db.rollback()
        # La base es la última defensa: una venta confirmada por vehículo.
        if _restriccion(error) != VENTA_REPETIDA:
            raise
        raise _conflicto("El vehículo ya tiene una venta confirmada") from error
    db.refresh(venta)
    return salida(db, usuario, venta)


# --- Anulación -------------------------------------------------------------------------


@router.post("/{venta_id}/anular", response_model=VentaDueno)
def anular(venta_id: uuid.UUID, db: DB, dueno: Dueno) -> VentaDueno:
    """Deshace la venta sin borrarla (decisión 3).

    El vehículo vuelve al stock (señado, si tenía una seña, que vuelve a estar vigente).
    Los vehículos que entraron en permuta se archivan, si siguen como entraron.
    """
    venta = obtener_venta(db, dueno, venta_id)
    if venta.estado != EstadoVenta.CONFIRMADA:
        raise _conflicto("La venta ya está anulada")

    ids_permuta = db.scalars(
        select(PagoVenta.vehiculo_permuta_id).where(
            PagoVenta.venta_id == venta.id, PagoVenta.vehiculo_permuta_id.is_not(None)
        )
    )
    for entro in (db.get(Vehiculo, i, with_for_update=True) for i in ids_permuta):
        if entro.estado in ESTADOS_PERMUTA_SIN_TOCAR:
            entro.estado = EstadoVehiculo.RETIRADO
        elif entro.estado != EstadoVehiculo.RETIRADO:
            raise _conflicto(
                f"El vehículo que entró en permuta ya está {entro.estado.value}: "
                "resolvé eso antes de anular la venta"
            )

    vehiculo = db.get(Vehiculo, venta.vehiculo_id, with_for_update=True)
    vehiculo.estado = EstadoVehiculo.DISPONIBLE
    if venta.sena_id is not None:
        db.get(Sena, venta.sena_id).estado = EstadoSena.VIGENTE
        vehiculo.estado = EstadoVehiculo.SENADO
    venta.estado = EstadoVenta.ANULADA
    db.commit()
    return salida(db, dueno, venta)
