import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    SmallInteger,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin
from app.models.enums import EstadoSena, Moneda, pg_enum


class Sena(IdMixin, TimestampMixin, Base):
    """Plata que deja un cliente para reservar un vehículo (docs, sección 9).

    Mientras está vigente, el vehículo está señado y solo se presupuesta a ese cliente,
    con la seña descontada. Termina aplicada (en la venta), devuelta o perdida.
    """

    __tablename__ = "sena"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "vehiculo_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_sena_vehiculo_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "cliente_id"],
            ["cliente.agencia_id", "cliente.id"],
            name="fk_sena_cliente_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_sena_usuario_misma_agencia",
        ),
        # Para que el presupuesto apunte a (agencia_id, sena_id).
        UniqueConstraint("agencia_id", "id", name="uq_sena_agencia_id_id"),
        # Una sola seña vigente por vehículo: dos clientes no pueden reservar el mismo auto.
        Index(
            "uq_sena_vigente_por_vehiculo",
            "agencia_id",
            "vehiculo_id",
            unique=True,
            postgresql_where=text("estado = 'vigente'"),
        ),
        CheckConstraint("monto > 0", name="monto_positivo"),
        CheckConstraint("vencimiento_dias BETWEEN 1 AND 90", name="vencimiento_razonable"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    vehiculo_id: Mapped[uuid.UUID] = mapped_column(index=True)
    cliente_id: Mapped[uuid.UUID] = mapped_column(index=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(index=True)  # vendedor que la registró
    monto: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moneda: Mapped[Moneda] = mapped_column(pg_enum(Moneda, "moneda"))
    fecha: Mapped[date]
    vencimiento_dias: Mapped[int] = mapped_column(SmallInteger)
    # La calcula la base, como en el presupuesto.
    fecha_vencimiento: Mapped[date] = mapped_column(
        Computed("fecha + vencimiento_dias", persisted=True)
    )
    estado: Mapped[EstadoSena] = mapped_column(
        pg_enum(EstadoSena, "estado_sena"), server_default=EstadoSena.VIGENTE.value
    )
