"""Importa todos los modelos para que queden registrados en Base.metadata (lo usa Alembic)."""

from app.models.agencia import Agencia
from app.models.sucursal import Sucursal
from app.models.usuario import Usuario
from app.models.vehiculo import Vehiculo

__all__ = ["Agencia", "Sucursal", "Usuario", "Vehiculo"]
