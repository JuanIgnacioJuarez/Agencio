import uuid

from sqlalchemy import Computed, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin
from app.db.texto import CON_TILDE, SIN_TILDE


def _vector(columna: str, peso: str) -> str:
    # Sin tildes y en minúsculas, como la búsqueda de clientes. 'spanish' reduce cada
    # palabra a su raíz: "cuotas" y "cuota" coinciden.
    return (
        f"setweight(to_tsvector('spanish'::regconfig, translate(lower({columna}),"
        f" '{CON_TILDE}', '{SIN_TILDE}')), '{peso}')"
    )


class TextoAgencia(IdMixin, TimestampMixin, Base):
    """Información de la agencia que carga el dueño: financiación, garantía, horarios.

    El asistente la busca con búsqueda de texto completo de PostgreSQL (semana 5).
    """

    __tablename__ = "texto_agencia"
    __table_args__ = (
        UniqueConstraint("agencia_id", "titulo", name="uq_texto_agencia_titulo"),
        Index("ix_texto_agencia_busqueda", "busqueda", postgresql_using="gin"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    titulo: Mapped[str] = mapped_column(String(80))
    contenido: Mapped[str] = mapped_column(Text)
    # Calculada por la base: el título pesa más que el contenido al ordenar resultados.
    busqueda: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(f"{_vector('titulo', 'A')} || {_vector('contenido', 'B')}", persisted=True),
        deferred=True,
    )
