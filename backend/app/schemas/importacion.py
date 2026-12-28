"""Esquemas de la importación de stock desde un Excel. Solo los ve el dueño: llevan costos."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.models.enums import (
    Carroceria,
    Color,
    Combustible,
    EstadoFilaImportacion,
    EstadoVehiculo,
    Moneda,
    Origen,
    TipoVehiculo,
    Transmision,
)
from app.schemas.vehiculo import Anio, Monto, _CamposVehiculo


class DatosFila(_CamposVehiculo):
    """El vehículo que va quedando de una fila. Lo que falta, en null.

    Sirve también para corregir: se aplican solo los campos que se mandan.
    """

    sucursal_id: uuid.UUID | None = None
    origen: Origen | None = None
    tipo_vehiculo: TipoVehiculo | None = None
    marca: str | None = Field(default=None, min_length=1, max_length=60)
    modelo: str | None = Field(default=None, min_length=1, max_length=80)
    version: str | None = Field(default=None, max_length=120)
    anio: Anio | None = None
    kilometraje: int | None = Field(default=None, ge=0, le=2_000_000)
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


class CeldaSalida(BaseModel):
    titulo: str
    valor: str


class FilaSalida(BaseModel):
    id: uuid.UUID
    numero: int
    estado: EstadoFilaImportacion
    original: list[CeldaSalida]
    datos: DatosFila | None
    # Campos obligatorios sin completar.
    faltan: list[str]
    # Impide cargarla: la patente ya está en el stock o en otra fila.
    repetida: str | None
    # Para mirar, pero no impide cargarla.
    avisos: list[str]
    lista: bool


class ColumnaSalida(BaseModel):
    titulo: str
    campo: str


class ImportacionResumen(BaseModel):
    id: uuid.UUID
    archivo: str
    creado_en: datetime
    total: int
    pendientes: int  # faltan interpretar
    en_revision: int
    importadas: int


class ImportacionSalida(ImportacionResumen):
    sucursal_id: uuid.UUID
    columnas: list[ColumnaSalida]
    avisos: list[str]
    filas: list[FilaSalida]


class Avance(BaseModel):
    total: int
    pendientes: int


Ids = Annotated[list[uuid.UUID], Field(min_length=1, max_length=600)]


class CambioFilas(BaseModel):
    """El mismo cambio en una o varias filas ("estos 12 son nafta")."""

    ids: Ids
    datos: DatosFila | None = None
    descartar: bool | None = None  # true la saca, false la recupera


class Confirmacion(BaseModel):
    estado: Literal[EstadoVehiculo.EN_PREPARACION, EstadoVehiculo.DISPONIBLE] = (
        EstadoVehiculo.EN_PREPARACION
    )


class ResultadoImportacion(BaseModel):
    cargados: int
    quedan: int  # en revisión: les falta algo o están repetidas
