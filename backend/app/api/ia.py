"""Funciones de IA del asistente Agencio y su registro de uso."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

import anthropic
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.deps import DB, Dueno, UsuarioActual
from app.api.vehiculos import obtener_vehiculo
from app.ia.cliente import get_cliente_ia
from app.ia.descripciones import generar_descripcion
from app.ia.llamada import ErrorIA
from app.models import UsoIA

router = APIRouter(tags=["asistente Agencio"])

ClienteIA = Annotated[anthropic.Anthropic, Depends(get_cliente_ia)]


class DescripcionGenerada(BaseModel):
    """Borrador para revisar. Para publicarlo, guardarlo con PATCH /vehiculos/{id}."""

    descripcion: str


@router.post("/vehiculos/{vehiculo_id}/descripcion", response_model=DescripcionGenerada)
def generar(
    vehiculo_id: uuid.UUID, db: DB, usuario: UsuarioActual, cliente: ClienteIA
) -> DescripcionGenerada:
    vehiculo = obtener_vehiculo(db, vehiculo_id)
    try:
        resultado = generar_descripcion(cliente=cliente, db=db, usuario=usuario, vehiculo=vehiculo)
    except ErrorIA as error:
        codigo = (
            status.HTTP_502_BAD_GATEWAY if error.disponible else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        raise HTTPException(codigo, error.mensaje) from error
    return DescripcionGenerada(descripcion=resultado.texto)


# --- Uso de IA (solo el dueño) ------------------------------------------------------


class LlamadaIA(BaseModel):
    model_config = {"from_attributes": True}

    funcion: str
    modelo: str
    input_tokens: int
    output_tokens: int
    cache_read_input_tokens: int
    costo_usd: Decimal
    latencia_ms: int
    stop_reason: str | None
    creado_en: datetime


class ResumenUsoIA(BaseModel):
    llamadas: int
    input_tokens: int
    output_tokens: int
    costo_usd: Decimal
    ultimas: list[LlamadaIA]


@router.get("/uso-ia", response_model=ResumenUsoIA)
def uso_ia(
    db: DB,
    _: Dueno,
    desde: datetime | None = None,
    ultimas: Annotated[int, Query(ge=0, le=100)] = 20,
) -> ResumenUsoIA:
    """Totales de la agencia (desde una fecha, opcional) y las últimas llamadas."""
    filtro = [UsoIA.creado_en >= desde] if desde else []
    llamadas, entrada, salida, costo = db.execute(
        select(
            func.count(UsoIA.id),
            func.coalesce(func.sum(UsoIA.input_tokens), 0),
            func.coalesce(func.sum(UsoIA.output_tokens), 0),
            func.coalesce(func.sum(UsoIA.costo_usd), 0),
        ).where(*filtro)
    ).one()
    recientes = db.scalars(
        select(UsoIA).where(*filtro).order_by(UsoIA.creado_en.desc()).limit(ultimas)
    )
    return ResumenUsoIA(
        llamadas=llamadas,
        input_tokens=entrada,
        output_tokens=salida,
        costo_usd=costo,
        ultimas=[LlamadaIA.model_validate(u) for u in recientes],
    )
