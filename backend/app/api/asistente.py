"""Asistente interno Agencio: conversación con herramientas del sistema."""

import uuid
from typing import Annotated

import anthropic
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import DB, UsuarioActual
from app.api.ia import error_http
from app.ia.asistente import ConversacionLarga, responder
from app.ia.cliente import get_cliente_ia
from app.ia.llamada import ErrorIA
from app.models import Conversacion

router = APIRouter(prefix="/asistente", tags=["asistente Agencio"])

ClienteIA = Annotated[anthropic.Anthropic, Depends(get_cliente_ia)]


class Mensaje(BaseModel):
    mensaje: str = Field(min_length=1, max_length=2000)
    # Sin id empieza una conversación nueva.
    conversacion_id: uuid.UUID | None = None


class AccionSalida(BaseModel):
    herramienta: str
    ok: bool
    creado_id: str | None = None  # p. ej. el presupuesto creado, para abrirlo


class RespuestaAsistente(BaseModel):
    conversacion_id: uuid.UUID
    respuesta: str
    acciones: list[AccionSalida]


@router.post("", response_model=RespuestaAsistente)
def conversar(
    datos: Mensaje, db: DB, usuario: UsuarioActual, cliente: ClienteIA
) -> RespuestaAsistente:
    conversacion = None
    if datos.conversacion_id:
        # Solo el usuario que la empezó puede continuarla (RLS ya limita a la agencia).
        conversacion = db.scalar(
            select(Conversacion).where(
                Conversacion.id == datos.conversacion_id,
                Conversacion.usuario_id == usuario.id,
            )
        )
        if conversacion is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversación no encontrada")
    try:
        resultado = responder(
            cliente=cliente,
            db=db,
            usuario=usuario,
            conversacion=conversacion,
            mensaje=datos.mensaje,
        )
    except ConversacionLarga:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "La conversación es muy larga: empezá una nueva"
        ) from None
    except ErrorIA as error:
        raise error_http(error) from error
    return RespuestaAsistente(
        conversacion_id=resultado.conversacion.id,
        respuesta=resultado.texto,
        acciones=[AccionSalida(**vars(a)) for a in resultado.acciones],
    )
