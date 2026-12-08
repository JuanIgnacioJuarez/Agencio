"""Funciones de IA del asistente Agencio y su registro de uso."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

import anthropic
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.api.deps import DB, Dueno, UsuarioActual
from app.api.vehiculos import obtener_vehiculo
from app.ia.carga_rapida import extraer_vehiculo
from app.ia.cliente import get_cliente_ia
from app.ia.descripciones import generar_descripcion
from app.ia.limite import gastado_en_el_mes, limite_de
from app.ia.llamada import ErrorIA, LimiteAlcanzado
from app.models import Sucursal, UsoIA, Usuario
from app.schemas.vehiculo import BorradorVehiculo, VehiculoCrear

router = APIRouter(tags=["asistente Agencio"])

ClienteIA = Annotated[anthropic.Anthropic, Depends(get_cliente_ia)]


class DescripcionGenerada(BaseModel):
    """Borrador para revisar. Para publicarlo, guardarlo con PATCH /vehiculos/{id}."""

    descripcion: str


def error_http(error: ErrorIA) -> HTTPException:
    # 429: límite de gasto. 502: la IA respondió algo que no sirve. 503: no está disponible.
    if isinstance(error, LimiteAlcanzado):
        return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, error.mensaje)
    if error.disponible:
        return HTTPException(status.HTTP_502_BAD_GATEWAY, error.mensaje)
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, error.mensaje)


@router.post("/vehiculos/{vehiculo_id}/descripcion", response_model=DescripcionGenerada)
def generar(
    vehiculo_id: uuid.UUID, db: DB, usuario: UsuarioActual, cliente: ClienteIA
) -> DescripcionGenerada:
    vehiculo = obtener_vehiculo(db, vehiculo_id)
    try:
        resultado = generar_descripcion(cliente=cliente, db=db, usuario=usuario, vehiculo=vehiculo)
    except ErrorIA as error:
        raise error_http(error) from error
    return DescripcionGenerada(descripcion=resultado.texto)


# --- Carga rápida ----------------------------------------------------------------------


class TextoCargaRapida(BaseModel):
    texto: str = Field(min_length=3, max_length=1000)


class CargaRapida(BaseModel):
    """Borrador para revisar y completar. Para guardarlo, POST /vehiculos."""

    vehiculo: BorradorVehiculo
    faltantes: list[str]  # campos obligatorios que el texto no dijo
    advertencias: list[str]  # datos descartados o dudosos
    otros_datos: list[str]  # info útil sin campo propio (sirve para la descripción)


# Lo que hay que completar antes de guardar (recibe_permuta tiene valor por defecto).
OBLIGATORIOS = [n for n, c in VehiculoCrear.model_fields.items() if c.is_required()]


def _sucursal_sugerida(db: DB, usuario: Usuario) -> uuid.UUID | None:
    """La del vendedor; para el dueño, la única si la agencia tiene una sola."""
    if usuario.sucursal_id:
        return usuario.sucursal_id
    ids = db.scalars(select(Sucursal.id).limit(2)).all()
    return ids[0] if len(ids) == 1 else None


@router.post("/vehiculos/carga-rapida", response_model=CargaRapida)
def carga_rapida(
    datos: TextoCargaRapida, db: DB, usuario: UsuarioActual, cliente: ClienteIA
) -> CargaRapida:
    """Convierte un texto libre en un borrador de vehículo. No guarda nada."""
    try:
        revision = extraer_vehiculo(cliente=cliente, db=db, usuario=usuario, texto=datos.texto)
    except ErrorIA as error:
        raise error_http(error) from error

    borrador = BorradorVehiculo(sucursal_id=_sucursal_sugerida(db, usuario), **revision.campos)
    valores = borrador.model_dump()
    faltantes = [campo for campo in OBLIGATORIOS if valores.get(campo) is None]
    if borrador.tipo_vehiculo == "moto" and borrador.cilindrada is None:
        faltantes.append("cilindrada")
    return CargaRapida(
        vehiculo=borrador,
        faltantes=faltantes,
        advertencias=revision.advertencias,
        otros_datos=revision.otros_datos,
    )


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
    gastado_mes_usd: Decimal  # este mes calendario, hora argentina
    limite_mes_usd: Decimal
    ultimas: list[LlamadaIA]


@router.get("/uso-ia", response_model=ResumenUsoIA)
def uso_ia(
    db: DB,
    dueno: Dueno,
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
        gastado_mes_usd=gastado_en_el_mes(db, dueno.agencia_id),
        limite_mes_usd=limite_de(db, dueno.agencia_id),
        ultimas=[LlamadaIA.model_validate(u) for u in recientes],
    )
