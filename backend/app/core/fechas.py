"""Fechas del negocio. Todas las agencias están en Argentina.

El servidor puede correr en UTC (Render): a las 22 h de Mendoza ya es "mañana" en UTC.
Un presupuesto emitido a la noche tiene que llevar la fecha local.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

ZONA = ZoneInfo("America/Argentina/Buenos_Aires")


def ahora() -> datetime:
    return datetime.now(ZONA)


def hoy() -> date:
    return ahora().date()
