import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from app.models.enums import EstadoPresupuesto, Moneda
from app.schemas.vehiculo import Monto


class PresupuestoCrear(BaseModel):
    vehiculo_id: uuid.UUID
    cliente_id: uuid.UUID
    # Sin precio se usa el de venta del vehículo.
    precio: Monto | None = None
    moneda: Moneda | None = None
    validez_dias: int = Field(default=7, ge=1, le=90)
    observaciones: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _precio_con_moneda(self) -> "PresupuestoCrear":
        if (self.precio is None) != (self.moneda is None):
            raise ValueError("El precio y su moneda van juntos")
        return self


class PresupuestoSalida(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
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
