import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, create_model, model_validator

from app.models.enums import DestinoPermuta, EstadoVenta, Moneda, Origen, TipoPago
from app.schemas.presupuesto import Cotizacion, PagoLinea
from app.schemas.sena import MontoPositivo
from app.schemas.vehiculo import VehiculoCrear, _CamposVehiculo, validar_reglas_vehiculo

# El vehículo que entra en permuta se carga como uno nuevo, salvo lo que pone la venta:
# la sucursal (la de la venta), el origen (permuta) y el costo (el valor que se le tomó).
_LOS_PONE_LA_VENTA = {"sucursal_id", "origen", "costo", "moneda_costo"}
_VehiculoPermutaBase = create_model(
    "_VehiculoPermutaBase",
    __base__=_CamposVehiculo,
    **{
        nombre: (campo.annotation, campo)
        for nombre, campo in VehiculoCrear.model_fields.items()
        if nombre not in _LOS_PONE_LA_VENTA
    },
)


class VehiculoPermuta(_VehiculoPermutaBase):
    # La agencia elige si queda en preparación o disponible (docs, sección 9).
    estado: Literal["en_preparacion", "disponible"] = "en_preparacion"

    @model_validator(mode="after")
    def _reglas(self) -> "VehiculoPermuta":
        validar_reglas_vehiculo({**self.model_dump(), "origen": Origen.PERMUTA})
        return self


class PagoVentaLinea(PagoLinea):
    """Una línea de pago. Si es una permuta, trae el vehículo que entra al stock.

    En la venta de un consignado, el dueño elige el destino de la permuta. Sin destino
    queda pendiente; para el consignante no entra al stock y no hace falta el vehículo.
    """

    vehiculo: VehiculoPermuta | None = None
    destino: DestinoPermuta | None = None

    @model_validator(mode="after")
    def _permuta_con_vehiculo(self) -> "PagoVentaLinea":
        if self.tipo != TipoPago.PERMUTA:
            if self.vehiculo is not None or self.destino is not None:
                raise ValueError("El vehículo y el destino van solo en una permuta")
        elif self.vehiculo is None and self.destino != DestinoPermuta.CONSIGNANTE:
            raise ValueError("Una permuta lleva el vehículo que entra")
        return self


class DestinoDePermuta(BaseModel):
    destino: DestinoPermuta


class VentaCrear(BaseModel):
    vehiculo_id: uuid.UUID
    cliente_id: uuid.UUID
    # El presupuesto que la originó, si lo hubo.
    presupuesto_id: uuid.UUID | None = None
    # Sin precio se usa el del presupuesto o, si no hay, el de venta del vehículo.
    precio_final: MontoPositivo | None = None
    moneda: Moneda | None = None
    # Pesos por dólar, cargada a mano. Obligatoria si hay montos en las dos monedas.
    cotizacion_usd: Cotizacion | None = None
    # Sin fecha, hoy. Se puede cargar una venta cerrada hace hasta 60 días.
    fecha: date | None = None
    # Solo el dueño puede asignar la venta a otro vendedor.
    usuario_id: uuid.UUID | None = None
    # Con la seña (que entra sola), tienen que sumar el precio final.
    pagos: list[PagoVentaLinea] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _precio_con_moneda(self) -> "VentaCrear":
        if (self.precio_final is None) != (self.moneda is None):
            raise ValueError("El precio final y su moneda van juntos")
        return self


class PagoVentaSalida(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    tipo: TipoPago
    monto: Decimal
    moneda: Moneda
    detalle: str | None
    vehiculo_permuta_id: uuid.UUID | None
    # Vacío en una permuta: falta que el dueño decida su destino.
    destino_permuta: DestinoPermuta | None


class VentaVendedor(BaseModel):
    """Lo que ve un vendedor: la venta sin la ganancia."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    vehiculo_id: uuid.UUID
    cliente_id: uuid.UUID
    usuario_id: uuid.UUID
    sucursal_id: uuid.UUID
    presupuesto_id: uuid.UUID | None
    sena_id: uuid.UUID | None
    precio_final: Decimal
    moneda: Moneda
    cotizacion_usd: Decimal | None
    fecha: date
    estado: EstadoVenta
    creado_en: datetime
    pagos: list[PagoVentaSalida] = []
    cliente_nombre: str
    vehiculo_nombre: str  # "Volkswagen Gol Trend 2015"
    vendedor_nombre: str


class VentaDueno(VentaVendedor):
    """Lo que ve el dueño: con la ganancia, en la moneda del precio final.

    Queda vacía si falta el costo, o la cotización para pasarlo a esa moneda.
    """

    ganancia: Decimal | None = None
