import uuid

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin


class Sucursal(IdMixin, TimestampMixin, Base):
    __tablename__ = "sucursal"
    __table_args__ = (
        # Permite que otras tablas apunten a (agencia_id, id) y así la base garantiza
        # que una sucursal referenciada pertenece a la misma agencia.
        UniqueConstraint("agencia_id", "id", name="uq_sucursal_agencia_id_id"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    nombre: Mapped[str] = mapped_column(String(120))
    direccion: Mapped[str] = mapped_column(String(200))
    telefono: Mapped[str | None] = mapped_column(String(30))
    whatsapp: Mapped[str | None] = mapped_column(String(30))  # botón del panel público
