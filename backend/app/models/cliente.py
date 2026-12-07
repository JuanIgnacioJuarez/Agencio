import uuid

from sqlalchemy import ForeignKey, ForeignKeyConstraint, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin


class Cliente(IdMixin, TimestampMixin, Base):
    """Comprador o consignante. El vendedor solo ve los clientes que cargó él."""

    __tablename__ = "cliente"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_cliente_usuario_misma_agencia",
        ),
        # DNI único por agencia (decisiones, punto 5). Sin DNI se permite repetir.
        UniqueConstraint("agencia_id", "dni", name="uq_cliente_agencia_dni"),
        UniqueConstraint("agencia_id", "id", name="uq_cliente_agencia_id_id"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    usuario_id: Mapped[uuid.UUID] = mapped_column(index=True)  # vendedor que lo cargó
    nombre: Mapped[str] = mapped_column(String(80))
    apellido: Mapped[str] = mapped_column(String(80))
    dni: Mapped[str | None] = mapped_column(String(10))  # solo dígitos
    telefono: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(254))
    notas: Mapped[str | None] = mapped_column(Text)
