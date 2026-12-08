import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

Titulo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
# Corto a propósito: el asistente manda el texto entero al modelo cada vez que lo usa.
Contenido = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]


class TextoCrear(BaseModel):
    titulo: Titulo
    contenido: Contenido


class TextoEditar(BaseModel):
    titulo: Titulo | None = None
    contenido: Contenido | None = None


class TextoSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    titulo: str
    contenido: str
    actualizado_en: datetime
