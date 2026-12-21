import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import EstadoPresupuesto, Moneda, TipoPago
from app.schemas.sena import MontoPositivo
from app.schemas.vehiculo import Monto

Cotizacion = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]


class PagoLinea(BaseModel):
    """Una línea de la forma de pago: cuánto, en qué moneda y cómo."""

    tipo: TipoPago
    monto: MontoPositivo
    moneda: Moneda
    detalle: str | None = Field(default=None, max_length=300)

    @field_validator("tipo")
    @classmethod
    def _sin_sena(cls, tipo: TipoPago) -> TipoPago:
        if tipo == TipoPago.SENA:
            raise ValueError("La seña se carga sola: no la mandes como línea de pago")
        return tipo


class PresupuestoCrear(BaseModel):
    vehiculo_id: uuid.UUID
    cliente_id: uuid.UUID
    # Sin precio se usa el de venta del vehículo.
    precio: Monto | None = None
    moneda: Moneda | None = None
    validez_dias: int = Field(default=7, ge=1, le=90)
    observaciones: str | None = Field(default=None, max_length=1000)
    # Opcionales. Si se detallan, tienen que sumar el precio (con la seña incluida).
    pagos: list[PagoLinea] = Field(default_factory=list, max_length=10)
    # Pesos por dólar. Obligatoria si la seña o algún pago está en otra moneda.
    cotizacion_usd: Cotizacion | None = None

    @model_validator(mode="after")
    def _precio_con_moneda(self) -> "PresupuestoCrear":
        if (self.precio is None) != (self.moneda is None):
            raise ValueError("El precio y su moneda van juntos")
        return self


class PagoSalida(BaseModel):
    model_config = {"from_attributes": True}

    tipo: TipoPago
    monto: Decimal
    moneda: Moneda
    detalle: str | None


class SenaDescontada(BaseModel):
    id: uuid.UUID
    monto: Decimal
    moneda: Moneda


class PresupuestoSalida(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    numero: int  # correlativo por agencia
    vehiculo_id: uuid.UUID
    cliente_id: uuid.UUID
    usuario_id: uuid.UUID
    sucursal_id: uuid.UUID
    precio: Decimal
    moneda: Moneda
    validez_dias: int
    fecha_emision: date
    fecha_vencimiento: date
    estado: EstadoPresupuesto
    observaciones: str | None
    token_publico: str
    creado_en: datetime
    cotizacion_usd: Decimal | None
    sena: SenaDescontada | None = None
    pagos: list[PagoSalida] = []
    # Lo que falta pagar: el precio menos la seña (convertida a la moneda del precio).
    saldo: Decimal
    # Para mostrarlo en una lista sin pedir cada cliente y cada vehículo aparte.
    cliente_nombre: str
    vehiculo_nombre: str  # "Volkswagen Gol Trend 2015"
    # El presupuesto online para mandarle al cliente (el mismo que figura en el PDF).
    link: str
