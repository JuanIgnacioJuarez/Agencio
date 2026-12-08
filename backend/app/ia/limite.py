"""Límite de gasto mensual de IA por agencia (semana 7).

Protege el margen de la suscripción: un uso desmedido (o un bucle roto) no puede gastar
más que el límite. Se controla antes de cada llamada a la API, con lo ya registrado en
uso_ia este mes (hora argentina). La llamada que cruza el límite se termina de pagar:
el límite puede pasarse por lo que cuesta una llamada, unos centavos.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.fechas import ahora
from app.models import Agencia, UsoIA

MESES = (
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"
).split()


def inicio_del_mes() -> datetime:
    return ahora().replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def gastado_en_el_mes(db: Session, agencia_id: uuid.UUID) -> Decimal:
    return db.scalar(
        select(func.coalesce(func.sum(UsoIA.costo_usd), 0)).where(
            UsoIA.agencia_id == agencia_id, UsoIA.creado_en >= inicio_del_mes()
        )
    )


def limite_de(db: Session, agencia_id: uuid.UUID) -> Decimal:
    """El de la agencia si tiene uno propio; si no, el general."""
    propio = db.scalar(select(Agencia.limite_ia_usd_mensual).where(Agencia.id == agencia_id))
    return propio if propio is not None else get_settings().limite_ia_usd_mensual


def proximo_mes() -> str:
    inicio = inicio_del_mes()
    return f"1 de {MESES[inicio.month % 12]}"
