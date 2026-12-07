import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin
from app.models.enums import Rol, pg_enum


class Usuario(IdMixin, TimestampMixin, Base):
    __tablename__ = "usuario"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "sucursal_id"],
            ["sucursal.agencia_id", "sucursal.id"],
            name="fk_usuario_sucursal_misma_agencia",
        ),
        # El dueño ve todas las sucursales; el vendedor pertenece a una.
        CheckConstraint("rol = 'dueno' OR sucursal_id IS NOT NULL", name="vendedor_con_sucursal"),
        # El login es por email, así que es único en toda la plataforma.
        Index("uq_usuario_email", text("lower(email)"), unique=True),
        # Para las claves compuestas de clientes, presupuestos y conversaciones.
        UniqueConstraint("agencia_id", "id", name="uq_usuario_agencia_id_id"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    sucursal_id: Mapped[uuid.UUID | None]
    nombre: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str] = mapped_column(String(255))
    rol: Mapped[Rol] = mapped_column(pg_enum(Rol, "rol"))
    activo: Mapped[bool] = mapped_column(server_default="true")
    # El vendedor recibe una contraseña inicial y la cambia en su primer ingreso.
    debe_cambiar_password: Mapped[bool] = mapped_column(server_default="false")
