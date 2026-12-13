"""Métricas del dueño (docs, funcionalidades de la v1): ganancia por mes, vehículos
vendidos, días en stock, ventas por vendedor, deuda con consignantes y capital invertido.

Sin IA (docs, sección 12): consultas fijas. Los conteos y promedios salen de SQL; la
ganancia y la liquidación usan las mismas funciones que las ventas y las consignaciones,
así sus reglas están en un solo lugar. Solo el dueño las ve.

Los montos van por moneda, sin convertir: sumar pesos y dólares exige una cotización, y
cada venta tiene la suya (o ninguna).
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import Date, Numeric, cast, func, literal, select, type_coerce
from sqlalchemy.orm import Session

from app.api.consignaciones import LiquidacionPendiente, calcular_liquidacion
from app.api.deps import DB, Dueno
from app.api.ventas import ganancia
from app.core.dinero import FaltaCotizacion
from app.core.fechas import ZONA, hoy
from app.models import Consignacion, Usuario, Vehiculo, Venta
from app.models.enums import EstadoConsignacion, EstadoVehiculo, EstadoVenta, Moneda, Origen
from app.schemas.metrica import (
    DeudaConsignantes,
    GananciaDelMes,
    Metricas,
    Monto,
    Stock,
    VentasDelVendedor,
)

router = APIRouter(prefix="/metricas", tags=["metricas"])

EN_STOCK = (EstadoVehiculo.DISPONIBLE, EstadoVehiculo.EN_PREPARACION, EstadoVehiculo.SENADO)
MESES_POR_DEFECTO = 12
MAX_DIAS = 731  # dos años: alcanza para comparar un año con el anterior


def periodo(fecha_desde: date | None, fecha_hasta: date | None) -> tuple[date, date]:
    """Sin fechas, los últimos 12 meses (el actual incluido, desde el día 1)."""
    hasta = fecha_hasta or hoy()
    if fecha_desde is None:
        meses = hasta.year * 12 + hasta.month - 1 - (MESES_POR_DEFECTO - 1)
        fecha_desde = date(meses // 12, meses % 12 + 1, 1)
    if fecha_desde > hasta:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "La fecha desde no puede ser posterior a hasta"
        )
    if (hasta - fecha_desde).days > MAX_DIAS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "El período puede ser de hasta dos años"
        )
    return fecha_desde, hasta


def _montos(por_moneda: dict[Moneda, Decimal]) -> list[Monto]:
    return [Monto(moneda=m, monto=por_moneda[m]) for m in Moneda if m in por_moneda]


@dataclass
class _Suma:
    vendidos: int = 0
    facturado: dict[Moneda, Decimal] = field(default_factory=lambda: defaultdict(Decimal))
    ganancia: dict[Moneda, Decimal] = field(default_factory=lambda: defaultdict(Decimal))
    sin_ganancia: int = 0

    def sumar(self, venta: Venta, ganancia_venta: Decimal | None) -> None:
        self.vendidos += 1
        self.facturado[venta.moneda] += venta.precio_final
        if ganancia_venta is None:
            self.sin_ganancia += 1
        else:
            self.ganancia[venta.moneda] += ganancia_venta


def _meses(desde: date, hasta: date) -> list[str]:
    meses = []
    anio, mes = desde.year, desde.month
    while (anio, mes) <= (hasta.year, hasta.month):
        meses.append(f"{anio:04d}-{mes:02d}")
        anio, mes = (anio + 1, 1) if mes == 12 else (anio, mes + 1)
    return meses


def _fecha_de_carga():
    # Hasta tener una fecha de ingreso propia, el vehículo entra al stock cuando se carga.
    return cast(func.timezone(ZONA.key, Vehiculo.creado_en), Date)


def _promedio_de_dias(dias) -> Numeric:
    # date - date es un entero de días en Postgres; se redondea a un decimal.
    return type_coerce(func.round(func.avg(dias), 1), Numeric)


def _stock(db: Session) -> Stock:
    en_stock = Vehiculo.estado.in_(EN_STOCK)
    vehiculos, dias = db.execute(
        select(func.count(), _promedio_de_dias(literal(hoy(), Date) - _fecha_de_carga())).where(
            en_stock
        )
    ).one()
    capital = db.execute(
        select(Vehiculo.moneda_costo, func.sum(Vehiculo.costo))
        .where(en_stock, Vehiculo.costo.is_not(None))
        .group_by(Vehiculo.moneda_costo)
    ).all()
    sin_costo = db.scalar(
        select(func.count()).where(
            en_stock, Vehiculo.origen != Origen.CONSIGNACION, Vehiculo.costo.is_(None)
        )
    )
    return Stock(
        vehiculos=vehiculos,
        dias_promedio=dias,
        capital_invertido=_montos(dict(capital)),
        sin_costo=sin_costo,
    )


def _deuda(db: Session) -> DeudaConsignantes:
    pendientes = db.scalars(
        select(Consignacion).where(
            Consignacion.estado == EstadoConsignacion.VENDIDA, Consignacion.liquidado.is_(False)
        )
    ).all()
    total: dict[Moneda, Decimal] = defaultdict(Decimal)
    sin_calcular = 0
    for consignacion in pendientes:
        try:
            monto, moneda = calcular_liquidacion(db, consignacion)
        except (LiquidacionPendiente, FaltaCotizacion):
            sin_calcular += 1
            continue
        total[moneda] += monto
    return DeudaConsignantes(
        total=_montos(total), consignaciones=len(pendientes), sin_calcular=sin_calcular
    )


def calcular(db: Session, fecha_desde: date, fecha_hasta: date) -> Metricas:
    """Las métricas de la agencia de la sesión (RLS). La usan la API y el asistente."""
    del_periodo = (
        Venta.estado == EstadoVenta.CONFIRMADA,
        Venta.fecha >= fecha_desde,
        Venta.fecha <= fecha_hasta,
    )
    filas = db.execute(
        select(Venta, Vehiculo, Consignacion, Usuario.nombre)
        .join(Vehiculo, Vehiculo.id == Venta.vehiculo_id)
        .outerjoin(Consignacion, Consignacion.vehiculo_id == Vehiculo.id)
        .join(Usuario, Usuario.id == Venta.usuario_id)
        .where(*del_periodo)
    ).all()

    total = _Suma()
    por_mes: dict[str, _Suma] = {mes: _Suma() for mes in _meses(fecha_desde, fecha_hasta)}
    por_vendedor: dict[uuid.UUID, _Suma] = defaultdict(_Suma)
    nombres: dict[uuid.UUID, str] = {}
    for venta, vehiculo, consignacion, nombre in filas:
        ganancia_venta = ganancia(venta, vehiculo, consignacion)
        total.sumar(venta, ganancia_venta)
        por_mes[venta.fecha.strftime("%Y-%m")].sumar(venta, ganancia_venta)
        por_vendedor[venta.usuario_id].sumar(venta, ganancia_venta)
        nombres[venta.usuario_id] = nombre

    # Una venta cargada con fecha anterior a la carga del vehículo cuenta como 0 días.
    dias_hasta_vender = db.scalar(
        select(_promedio_de_dias(func.greatest(Venta.fecha - _fecha_de_carga(), 0)))
        .join(Vehiculo, Vehiculo.id == Venta.vehiculo_id)
        .where(*del_periodo)
    )
    vendedores = sorted(por_vendedor.items(), key=lambda v: (-v[1].vendidos, nombres[v[0]]))
    return Metricas(
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        vendidos=total.vendidos,
        ganancia=_montos(total.ganancia),
        sin_ganancia=total.sin_ganancia,
        dias_hasta_vender=dias_hasta_vender,
        por_mes=[
            GananciaDelMes(
                mes=mes,
                vendidos=suma.vendidos,
                ganancia=_montos(suma.ganancia),
                sin_ganancia=suma.sin_ganancia,
            )
            for mes, suma in por_mes.items()
        ],
        por_vendedor=[
            VentasDelVendedor(
                usuario_id=usuario_id,
                nombre=nombres[usuario_id],
                vendidos=suma.vendidos,
                facturado=_montos(suma.facturado),
                ganancia=_montos(suma.ganancia),
                sin_ganancia=suma.sin_ganancia,
            )
            for usuario_id, suma in vendedores
        ],
        stock=_stock(db),
        deuda_consignantes=_deuda(db),
    )


@router.get("", response_model=Metricas)
def ver(
    db: DB,
    _: Dueno,
    fecha_desde: Annotated[date | None, Query()] = None,
    fecha_hasta: Annotated[date | None, Query()] = None,
):
    """Sin fechas, los últimos 12 meses. El stock y la deuda con consignantes son de hoy."""
    return calcular(db, *periodo(fecha_desde, fecha_hasta))
