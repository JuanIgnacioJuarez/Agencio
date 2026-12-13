import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from app.models.enums import Moneda


class Monto(BaseModel):
    """Los totales van por moneda, sin convertir: pesos y dólares no se suman."""

    moneda: Moneda
    monto: Decimal


class GananciaDelMes(BaseModel):
    mes: str  # AAAA-MM
    vendidos: int
    ganancia: list[Monto]
    sin_ganancia: int  # ventas cuya ganancia no se puede calcular (falta costo o cotización)


class VentasDelVendedor(BaseModel):
    usuario_id: uuid.UUID
    nombre: str
    vendidos: int
    facturado: list[Monto]
    ganancia: list[Monto]
    sin_ganancia: int


class Stock(BaseModel):
    """Lo que hay hoy en stock (disponible, en preparación o señado)."""

    vehiculos: int
    dias_promedio: Decimal | None  # antigüedad promedio, desde la carga
    capital_invertido: list[Monto]  # costo de los propios; los consignados no cuentan
    sin_costo: int  # propios sin costo cargado: el capital queda corto


class DeudaConsignantes(BaseModel):
    """Lo que hay que liquidar hoy: consignados vendidos y sin liquidar."""

    total: list[Monto]
    consignaciones: int
    sin_calcular: int  # falta la cotización o decidir una permuta


class Metricas(BaseModel):
    fecha_desde: date
    fecha_hasta: date
    vendidos: int
    ganancia: list[Monto]
    sin_ganancia: int
    # Días de la carga a la venta, de los vendidos en el período.
    dias_hasta_vender: Decimal | None
    por_mes: list[GananciaDelMes]
    por_vendedor: list[VentasDelVendedor]
    stock: Stock
    deuda_consignantes: DeudaConsignantes
