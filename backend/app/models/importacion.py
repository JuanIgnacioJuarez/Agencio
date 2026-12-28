import uuid
from typing import Any

from sqlalchemy import (
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin
from app.models.enums import EstadoFilaImportacion, Moneda, pg_enum


class Importacion(IdMixin, TimestampMixin, Base):
    """Un Excel de stock subido por el dueño, mientras lo revisa. El archivo no se guarda."""

    __tablename__ = "importacion"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_importacion_usuario_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "sucursal_id"],
            ["sucursal.agencia_id", "sucursal.id"],
            name="fk_importacion_sucursal_misma_agencia",
        ),
        UniqueConstraint("agencia_id", "id", name="uq_importacion_agencia_id_id"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    usuario_id: Mapped[uuid.UUID]
    sucursal_id: Mapped[uuid.UUID]  # a dónde van los que no digan otra
    archivo: Mapped[str] = mapped_column(String(200))  # el nombre, para reconocerla
    # Cómo se leyó cada columna: [{"titulo": ..., "campo": ...}].
    columnas: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    # La moneda que dice el título ("Precio U$S"), si la dice.
    moneda_precio: Mapped[Moneda | None] = mapped_column(pg_enum(Moneda, "moneda"))
    moneda_costo: Mapped[Moneda | None] = mapped_column(pg_enum(Moneda, "moneda"))
    avisos: Mapped[list[str]] = mapped_column(JSONB)


class FilaImportacion(IdMixin, TimestampMixin, Base):
    """Una fila del Excel: lo que decía y el vehículo que va quedando.

    `datos` es un borrador y puede estar incompleto, por eso es JSON y no las columnas de
    vehiculo: las reglas se aplican al confirmar, con VehiculoCrear. Lleva costos: solo lo
    ve el dueño.
    """

    __tablename__ = "importacion_fila"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "importacion_id"],
            ["importacion.agencia_id", "importacion.id"],
            name="fk_importacion_fila_misma_agencia",
            ondelete="CASCADE",
        ),
        UniqueConstraint("importacion_id", "numero", name="uq_importacion_fila_numero"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    importacion_id: Mapped[uuid.UUID]
    numero: Mapped[int]  # el número de fila en Excel
    original: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    datos: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    avisos: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")
    estado: Mapped[EstadoFilaImportacion] = mapped_column(
        pg_enum(EstadoFilaImportacion, "estado_fila_importacion"),
        server_default=EstadoFilaImportacion.PENDIENTE.value,
    )
