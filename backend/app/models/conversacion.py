import uuid
from typing import Any

from sqlalchemy import ForeignKey, ForeignKeyConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin


class Conversacion(IdMixin, TimestampMixin, Base):
    """Historial de una conversación con el asistente interno.

    Se guardan los mensajes tal como los devolvió la API (incluidos los bloques de
    razonamiento y de herramientas): para continuar, la API exige recibir el historial
    sin cambios. Solo la ve el usuario que la empezó.
    """

    __tablename__ = "conversacion"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_conversacion_usuario_misma_agencia",
            ondelete="CASCADE",
        ),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    usuario_id: Mapped[uuid.UUID] = mapped_column(index=True)
    mensajes: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
