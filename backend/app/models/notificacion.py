import uuid

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin
from app.models.enums import TipoNotificacion, pg_enum


class Notificacion(IdMixin, TimestampMixin, Base):
    """Aviso para un usuario (hoy, siempre un dueño): costo pendiente o cambio de precio."""

    __tablename__ = "notificacion"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_notificacion_usuario_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "vehiculo_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_notificacion_vehiculo_misma_agencia",
            ondelete="CASCADE",
        ),
        # La consulta de siempre: las no leídas de un usuario, las más nuevas primero.
        Index("ix_notificacion_usuario_leida", "usuario_id", "leida", "creado_en"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    usuario_id: Mapped[uuid.UUID]  # destinatario
    tipo: Mapped[TipoNotificacion] = mapped_column(pg_enum(TipoNotificacion, "tipo_notificacion"))
    vehiculo_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    mensaje: Mapped[str] = mapped_column(Text)
    leida: Mapped[bool] = mapped_column(server_default="false")
