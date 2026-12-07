import uuid

from pydantic import BaseModel, Field


class FotoSalida(BaseModel):
    id: uuid.UUID
    url: str
    orden: int
    es_portada: bool
    ancho: int
    alto: int


class OrdenFotos(BaseModel):
    """Todas las fotos del vehículo, en el orden nuevo."""

    ids: list[uuid.UUID] = Field(min_length=1)
