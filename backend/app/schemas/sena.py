import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field

from app.models.enums import EstadoSena, Moneda

MontoPositivo = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]


class SenaCrear(BaseModel):
    vehiculo_id: uuid.UUID
    cliente_id: uuid.UUID
    monto: MontoPositivo
    moneda: Moneda
    # Los define el vendedor (docs, sección 9).
    vencimiento_dias: int = Field(default=7, ge=1, le=90)


class SenaSalida(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    vehiculo_id: uuid.UUID
    cliente_id: uuid.UUID
    usuario_id: uuid.UUID
    monto: Decimal
    moneda: Moneda
    fecha: date
    vencimiento_dias: int
    fecha_vencimiento: date
    estado: EstadoSena
    # Vigente con la fecha pasada. El estado no cambia solo (no hay procesos programados
    # todavía): el dueño o el vendedor la cierran como devuelta o perdida.
    vencida: bool = False
    creado_en: datetime
    cliente_nombre: str
    vehiculo_nombre: str  # "Volkswagen Gol Trend 2015"
