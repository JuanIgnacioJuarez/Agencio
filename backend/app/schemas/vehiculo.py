"""Esquemas de vehículos.

Las reglas de validación repiten las restricciones de la base a propósito: la base es
la última defensa, y acá se validan antes para devolver un error claro (422) en lugar
de un error interno.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import (
    CARROCERIAS_AUTO,
    CARROCERIAS_MOTO,
    Carroceria,
    Color,
    Combustible,
    EstadoVehiculo,
    Moneda,
    Origen,
    TipoVehiculo,
    Transmision,
)

Monto = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
Anio = Annotated[int, Field(ge=1900, le=2100)]

# Estados que se pueden poner a mano. Señado, vendido y retirado los ponen las
# operaciones (seña, venta, archivar), no una edición.
ESTADOS_EDITABLES = {EstadoVehiculo.DISPONIBLE, EstadoVehiculo.EN_PREPARACION}


def validar_reglas_vehiculo(v: dict[str, Any]) -> None:
    """Reglas que combinan varios campos. Lanza ValueError con un mensaje para el usuario."""
    tipo, carroceria = v.get("tipo_vehiculo"), v.get("carroceria")
    if tipo == TipoVehiculo.AUTO and carroceria not in CARROCERIAS_AUTO:
        raise ValueError(f"La carrocería '{carroceria}' no corresponde a un auto")
    if tipo == TipoVehiculo.MOTO and carroceria not in CARROCERIAS_MOTO:
        raise ValueError(f"La carrocería '{carroceria}' no corresponde a una moto")
    if tipo == TipoVehiculo.MOTO and v.get("cilindrada") is None:
        raise ValueError("La cilindrada es obligatoria en las motos")
    if v.get("origen") == Origen.CONSIGNACION and v.get("costo") is not None:
        raise ValueError("Un vehículo en consignación no tiene costo: no es de la agencia")
    if (v.get("costo") is None) != (v.get("moneda_costo") is None):
        raise ValueError("El costo y su moneda van juntos")


class _CamposVehiculo(BaseModel):
    @field_validator("patente", check_fields=False)
    @classmethod
    def _normalizar_patente(cls, valor: str | None) -> str | None:
        return valor.replace(" ", "").replace("-", "").upper() if valor else valor


class VehiculoCrear(_CamposVehiculo):
    sucursal_id: uuid.UUID
    origen: Origen
    tipo_vehiculo: TipoVehiculo
    marca: str = Field(min_length=1, max_length=60)
    modelo: str = Field(min_length=1, max_length=80)
    version: str | None = Field(default=None, max_length=120)
    anio: Anio
    kilometraje: int = Field(ge=0)
    combustible: Combustible
    transmision: Transmision
    carroceria: Carroceria
    cilindrada: int | None = Field(default=None, gt=0, le=10000)
    color: Color
    color_detalle: str | None = Field(default=None, max_length=60)
    precio: Monto
    moneda_precio: Moneda
    costo: Monto | None = None
    moneda_costo: Moneda | None = None
    recibe_permuta: bool = False
    patente: str | None = Field(default=None, max_length=10)
    descripcion: str | None = Field(default=None, max_length=5000)

    @model_validator(mode="after")
    def _reglas(self) -> "VehiculoCrear":
        validar_reglas_vehiculo(self.model_dump())
        return self


class VehiculoEditar(_CamposVehiculo):
    """Edición parcial. La sucursal se cambia con un traslado (queda registrado), no acá."""

    origen: Origen | None = None
    tipo_vehiculo: TipoVehiculo | None = None
    marca: str | None = Field(default=None, min_length=1, max_length=60)
    modelo: str | None = Field(default=None, min_length=1, max_length=80)
    version: str | None = Field(default=None, max_length=120)
    anio: Anio | None = None
    kilometraje: int | None = Field(default=None, ge=0)
    combustible: Combustible | None = None
    transmision: Transmision | None = None
    carroceria: Carroceria | None = None
    cilindrada: int | None = Field(default=None, gt=0, le=10000)
    color: Color | None = None
    color_detalle: str | None = Field(default=None, max_length=60)
    precio: Monto | None = None
    moneda_precio: Moneda | None = None
    costo: Monto | None = None
    moneda_costo: Moneda | None = None
    recibe_permuta: bool | None = None
    patente: str | None = Field(default=None, max_length=10)
    estado: EstadoVehiculo | None = None
    descripcion: str | None = Field(default=None, max_length=5000)

    @field_validator("estado")
    @classmethod
    def _estado_editable(cls, valor: EstadoVehiculo | None) -> EstadoVehiculo | None:
        if valor is not None and valor not in ESTADOS_EDITABLES:
            raise ValueError("A mano solo se puede poner 'disponible' o 'en_preparacion'")
        return valor


class VehiculoVendedor(BaseModel):
    """Lo que ve un vendedor: todo menos el costo."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    sucursal_id: uuid.UUID
    origen: Origen
    tipo_vehiculo: TipoVehiculo
    marca: str
    modelo: str
    version: str | None
    anio: int
    kilometraje: int
    combustible: Combustible
    transmision: Transmision
    carroceria: Carroceria
    cilindrada: int | None
    color: Color
    color_detalle: str | None
    precio: Decimal
    moneda_precio: Moneda
    recibe_permuta: bool
    patente: str | None
    estado: EstadoVehiculo
    descripcion: str | None
    creado_en: datetime
    actualizado_en: datetime
    # Solo en la lista del stock: la foto de la fila. En la ficha van todas (GET .../fotos).
    portada_url: str | None = None


class VehiculoDueno(VehiculoVendedor):
    """Lo que ve el dueño: incluye el costo (puede estar pendiente de cargar)."""

    costo: Decimal | None
    moneda_costo: Moneda | None


class BorradorVehiculo(BaseModel):
    """Campos que la carga rápida pudo completar. Lo que falta queda en null.

    Sin costo: la carga rápida también la usan los vendedores (el dueño lo completa en
    el formulario antes de guardar).
    """

    sucursal_id: uuid.UUID | None
    origen: Origen | None
    tipo_vehiculo: TipoVehiculo | None
    marca: str | None
    modelo: str | None
    version: str | None
    anio: int | None
    kilometraje: int | None
    combustible: Combustible | None
    transmision: Transmision | None
    carroceria: Carroceria | None
    cilindrada: int | None
    color: Color | None
    color_detalle: str | None
    precio: Decimal | None
    moneda_precio: Moneda | None
    recibe_permuta: bool | None
    patente: str | None


class Traslado(BaseModel):
    sucursal_destino_id: uuid.UUID


class MovimientoSalida(BaseModel):
    id: uuid.UUID
    sucursal_origen_id: uuid.UUID
    sucursal_destino_id: uuid.UUID
    usuario_id: uuid.UUID
    usuario_nombre: str
    fecha: datetime


class CambioPrecioSalida(BaseModel):
    id: uuid.UUID
    precio_anterior: Decimal
    moneda_anterior: Moneda
    precio_nuevo: Decimal
    moneda_nueva: Moneda
    usuario_id: uuid.UUID
    usuario_nombre: str
    fecha: datetime
