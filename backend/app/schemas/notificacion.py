import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.enums import TipoNotificacion


class NotificacionSalida(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    tipo: TipoNotificacion
    vehiculo_id: uuid.UUID | None
    mensaje: str
    leida: bool
    creado_en: datetime


class ResumenNotificaciones(BaseModel):
    """Para el contador de la campanita."""

    no_leidas: int
