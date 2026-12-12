"""Esquemas del panel público y del link de presupuesto.

Solo campos públicos (docs, sección 6): nunca costo, patente, origen ni datos internos.
Las fotos y el logo van como URL; las rutas del almacenamiento no salen de la API.
"""

import uuid
from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel

from app.models.enums import (
    Carroceria,
    Color,
    Combustible,
    Moneda,
    TipoPago,
    TipoVehiculo,
    Transmision,
)


class OrdenCatalogo(StrEnum):
    RECIENTES = "recientes"
    PRECIO_MENOR = "precio_menor"
    PRECIO_MAYOR = "precio_mayor"


class AgenciaPublica(BaseModel):
    nombre: str
    slug: str
    whatsapp: str | None
    logo_url: str | None
    # Suscripción en solo lectura o cancelada: el frontend muestra el aviso de pausa.
    pausada: bool
    # Marcas con vehículos publicados, para el filtro.
    marcas: list[str]


class DatosVehiculoPublico(BaseModel):
    id: uuid.UUID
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


class VehiculoEnCatalogo(DatosVehiculoPublico):
    sucursal_nombre: str
    portada_url: str | None


class Catalogo(BaseModel):
    total: int
    vehiculos: list[VehiculoEnCatalogo]


class VehiculoPublico(DatosVehiculoPublico):
    descripcion: str | None
    sucursal_nombre: str
    sucursal_direccion: str
    # El de la sucursal o, si no tiene, el de la agencia.
    whatsapp: str | None
    fotos: list[str]


class EstadoLink(StrEnum):
    """Qué muestra la página del presupuesto compartido."""

    VIGENTE = "vigente"
    ACEPTADO = "aceptado"
    # "Este presupuesto venció, consultá con la agencia" + WhatsApp (docs, sección 10).
    VENCIDO = "vencido"
    # Rechazado, o el vehículo ya se vendió o se retiró: mismo aviso, sin datos.
    NO_DISPONIBLE = "no_disponible"
    # La agencia está en solo lectura o cancelada.
    PAUSADO = "pausado"


class ContactoAgencia(BaseModel):
    nombre: str
    slug: str
    logo_url: str | None
    whatsapp: str | None


class PagoPublico(BaseModel):
    tipo: TipoPago
    monto: Decimal
    moneda: Moneda
    detalle: str | None


class SenaPublica(BaseModel):
    monto: Decimal
    moneda: Moneda


class DetallePresupuesto(BaseModel):
    precio: Decimal
    moneda: Moneda
    fecha_emision: date
    fecha_vencimiento: date
    observaciones: str | None
    # Solo el nombre de pila: el link lo puede reenviar cualquiera.
    cliente_nombre: str
    vendedor_nombre: str
    sucursal_nombre: str
    sucursal_direccion: str
    vehiculo: DatosVehiculoPublico
    fotos: list[str]
    cotizacion_usd: Decimal | None
    sena: SenaPublica | None
    pagos: list[PagoPublico]
    # El precio menos la seña, en la moneda del precio.
    saldo: Decimal


class PresupuestoPublico(BaseModel):
    estado: EstadoLink
    agencia: ContactoAgencia
    # Solo si el estado es vigente o aceptado.
    presupuesto: DetallePresupuesto | None
