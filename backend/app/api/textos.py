"""Textos de la agencia: financiación, garantía, horarios, permutas, documentación.

Los carga y edita el dueño; todos los leen. El asistente interno los busca con la
herramienta buscar_info_agencia.

Búsqueda de texto completo de PostgreSQL (semana 5), no embeddings: cada agencia tiene
pocos textos cortos, los datos no salen de la base y no hace falta otro proveedor.
"""

import re
import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import DB, Dueno, UsuarioActual
from app.db.texto import sin_tildes
from app.models import TextoAgencia
from app.schemas.texto_agencia import TextoCrear, TextoEditar, TextoSalida

router = APIRouter(prefix="/textos", tags=["textos de la agencia"])

MAX_TEXTOS = 30
TITULO_REPETIDO = "uq_texto_agencia_titulo"


def consulta_de_busqueda(texto: str) -> str | None:
    """'¿Hay cuotas o financiación?' -> 'hay | cuotas | o | financiacion'.

    Con OR (|) alcanza con que aparezca alguna palabra; el orden por relevancia pone
    primero el texto con más coincidencias. PostgreSQL descarta las palabras vacías
    ("o", "de", "hay") y reduce el resto a su raíz. Solo letras y números: nada de la
    sintaxis de tsquery llega desde afuera.
    """
    palabras = re.findall(r"\w+", sin_tildes(texto))[:12]
    return " | ".join(palabras) or None


def buscar(db: Session, texto: str, limite: int = 3) -> list[TextoAgencia]:
    consulta = consulta_de_busqueda(texto)
    if consulta is None:
        return []
    tsquery = func.to_tsquery("spanish", consulta)
    rango = func.ts_rank(TextoAgencia.busqueda, tsquery)
    return list(
        db.scalars(
            select(TextoAgencia)
            .where(TextoAgencia.busqueda.op("@@")(tsquery))
            .order_by(rango.desc(), TextoAgencia.titulo)
            .limit(limite)
        )
    )


def titulos(db: Session) -> list[str]:
    return list(db.scalars(select(TextoAgencia.titulo).order_by(TextoAgencia.titulo)))


def _obtener(db: Session, texto_id: uuid.UUID) -> TextoAgencia:
    texto = db.get(TextoAgencia, texto_id)  # RLS: el de otra agencia no existe
    if texto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Texto no encontrado")
    return texto


def _guardar(db: Session, texto: TextoAgencia) -> TextoAgencia:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        restriccion = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if restriccion != TITULO_REPETIDO:
            raise
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya hay un texto con ese título") from error
    db.refresh(texto)
    return texto


@router.get("", response_model=list[TextoSalida])
def listar(
    db: DB,
    _usuario: UsuarioActual,
    buscar_texto: Annotated[str | None, Query(alias="buscar", max_length=200)] = None,
):
    if buscar_texto and buscar_texto.strip():
        return buscar(db, buscar_texto, limite=MAX_TEXTOS)
    return list(db.scalars(select(TextoAgencia).order_by(TextoAgencia.titulo)))


@router.post("", response_model=TextoSalida, status_code=status.HTTP_201_CREATED)
def crear(datos: TextoCrear, db: DB, dueno: Dueno):
    cantidad = db.scalar(select(func.count()).select_from(TextoAgencia))
    if cantidad >= MAX_TEXTOS:
        raise HTTPException(status.HTTP_409_CONFLICT, f"La agencia tiene hasta {MAX_TEXTOS} textos")
    texto = TextoAgencia(agencia_id=dueno.agencia_id, **datos.model_dump())
    db.add(texto)
    return _guardar(db, texto)


@router.patch("/{texto_id}", response_model=TextoSalida)
def editar(texto_id: uuid.UUID, datos: TextoEditar, db: DB, _dueno: Dueno):
    texto = _obtener(db, texto_id)
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        if valor is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"El campo {campo} no puede quedar vacío"
            )
        setattr(texto, campo, valor)
    return _guardar(db, texto)


@router.delete("/{texto_id}", status_code=status.HTTP_204_NO_CONTENT)
def borrar(texto_id: uuid.UUID, db: DB, _dueno: Dueno) -> Response:
    db.delete(_obtener(db, texto_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
