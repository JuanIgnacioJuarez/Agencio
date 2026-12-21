import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, model_validator

from app.models.enums import EstadoConsignacion, Moneda, TipoAcuerdo
from app.schemas.presupuesto import Cotizacion

ValorAcuerdo = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]


class Acuerdo(BaseModel):
    """Porcentaje para la agencia, monto fijo para la agencia o precio pactado para el dueño."""

    tipo_acuerdo: TipoAcuerdo
    valor_acuerdo: ValorAcuerdo
    # Solo para monto fijo y precio pactado: un porcentaje no tiene moneda.
    moneda: Moneda | None = None

    @model_validator(mode="after")
    def _segun_el_tipo(self):
        if self.tipo_acuerdo == TipoAcuerdo.PORCENTAJE:
            if self.moneda is not None:
                raise ValueError("Un porcentaje no lleva moneda")
            if self.valor_acuerdo >= 100:
                raise ValueError("El porcentaje tiene que ser menor que 100")
        elif self.moneda is None:
            raise ValueError("Un monto fijo o un precio pactado lleva su moneda")
        return self


class ConsignacionCrear(Acuerdo):
    vehiculo_id: uuid.UUID
    consignante_id: uuid.UUID  # un cliente de la agencia
    # Sin fecha, hoy. Puede ser anterior: el vehículo pudo haber llegado antes.
    fecha_inicio: date | None = None


class ConsignacionCambiar(Acuerdo):
    """El acuerdo nuevo completo. El anterior queda en el historial."""

    motivo: str | None = Field(default=None, max_length=300)


class Liquidar(BaseModel):
    # Solo si la venta no la tiene y hay montos en las dos monedas.
    cotizacion_usd: Cotizacion | None = None


class ConsignacionSalida(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    vehiculo_id: uuid.UUID
    consignante_id: uuid.UUID
    tipo_acuerdo: TipoAcuerdo
    valor_acuerdo: Decimal
    moneda: Moneda | None
    fecha_inicio: date
    estado: EstadoConsignacion
    liquidado: bool
    fecha_liquidacion: date | None
    monto_liquidado: Decimal | None
    moneda_liquidacion: Moneda | None
    creado_en: datetime
    consignante_nombre: str
    vehiculo_nombre: str
    # Vendida y sin liquidar: lo que le corresponde al consignante, o por qué no se sabe.
    a_liquidar: Decimal | None = None
    moneda_a_liquidar: Moneda | None = None
    liquidacion_pendiente: str | None = None
    # Hay montos en pesos y en dólares y la venta no tiene cotización: se pide al liquidar.
    falta_cotizacion: bool = False


class CambioConsignacionSalida(BaseModel):
    id: uuid.UUID
    tipo_acuerdo_anterior: TipoAcuerdo
    valor_anterior: Decimal
    moneda_anterior: Moneda | None
    tipo_acuerdo_nuevo: TipoAcuerdo
    valor_nuevo: Decimal
    moneda_nueva: Moneda | None
    fecha: date
    motivo: str | None
    usuario_id: uuid.UUID
    usuario_nombre: str
