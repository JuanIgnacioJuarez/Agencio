"""Importa todos los modelos para que queden registrados en Base.metadata (lo usa Alembic)."""

from app.models.agencia import Agencia
from app.models.cliente import Cliente
from app.models.consignacion import CambioConsignacion, Consignacion
from app.models.conversacion import Conversacion
from app.models.foto_vehiculo import FotoVehiculo
from app.models.historial_vehiculo import CambioPrecio, MovimientoVehiculo
from app.models.importacion import FilaImportacion, Importacion
from app.models.notificacion import Notificacion
from app.models.presupuesto import PagoPresupuesto, Presupuesto
from app.models.sena import Sena
from app.models.sucursal import Sucursal
from app.models.texto_agencia import TextoAgencia
from app.models.uso_ia import UsoIA
from app.models.usuario import Usuario
from app.models.vehiculo import Vehiculo
from app.models.venta import PagoVenta, Venta

__all__ = [
    "Agencia",
    "CambioConsignacion",
    "CambioPrecio",
    "Cliente",
    "Consignacion",
    "Conversacion",
    "FilaImportacion",
    "FotoVehiculo",
    "Importacion",
    "MovimientoVehiculo",
    "Notificacion",
    "PagoPresupuesto",
    "PagoVenta",
    "Presupuesto",
    "Sena",
    "Sucursal",
    "TextoAgencia",
    "UsoIA",
    "Usuario",
    "Vehiculo",
    "Venta",
]
