import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin


class UsoIA(IdMixin, Base):
    """Una llamada a la API de Claude: tokens, costo y latencia.

    Nunca guarda el contenido (ni lo que se mandó ni lo que respondió el modelo):
    los datos de cada agencia son privados. Solo métricas, para medir el costo por
    agencia y fijar el precio de la suscripción.
    """

    __tablename__ = "uso_ia"

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuario.id", ondelete="SET NULL")
    )
    funcion: Mapped[str] = mapped_column(String(40))  # p. ej. "descripcion"
    modelo: Mapped[str] = mapped_column(String(60))
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    cache_creation_input_tokens: Mapped[int] = mapped_column(server_default="0")
    cache_read_input_tokens: Mapped[int] = mapped_column(server_default="0")
    costo_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6))
    latencia_ms: Mapped[int]
    stop_reason: Mapped[str | None] = mapped_column(String(30))
    request_id: Mapped[str | None] = mapped_column(String(100))  # para reportar fallas
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
