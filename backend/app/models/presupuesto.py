import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin
from app.models.enums import EstadoPresupuesto, Moneda, pg_enum


class Presupuesto(IdMixin, TimestampMixin, Base):
    """Oferta de un vehículo a un cliente, con precio y días de validez.

    Pendiente: la seña que se descuenta (cuando exista Seña) y las líneas de pago
    (PagoPresupuesto).
    """

    __tablename__ = "presupuesto"
    __table_args__ = (
        # Cada referencia lleva agencia_id: la base garantiza que vehículo, cliente,
        # sucursal y vendedor son de la misma agencia que el presupuesto.
        ForeignKeyConstraint(
            ["agencia_id", "vehiculo_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_presupuesto_vehiculo_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "cliente_id"],
            ["cliente.agencia_id", "cliente.id"],
            name="fk_presupuesto_cliente_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "sucursal_id"],
            ["sucursal.agencia_id", "sucursal.id"],
            name="fk_presupuesto_sucursal_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_presupuesto_usuario_misma_agencia",
        ),
        CheckConstraint("precio >= 0", name="precio_positivo"),
        CheckConstraint("validez_dias BETWEEN 1 AND 90", name="validez_razonable"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    sucursal_id: Mapped[uuid.UUID]
    vehiculo_id: Mapped[uuid.UUID] = mapped_column(index=True)
    cliente_id: Mapped[uuid.UUID] = mapped_column(index=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(index=True)  # vendedor que lo armó
    precio: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moneda: Mapped[Moneda] = mapped_column(pg_enum(Moneda, "moneda"))
    validez_dias: Mapped[int] = mapped_column(SmallInteger)
    fecha_emision: Mapped[date]
    # La calcula la base: no puede quedar desfasada de la emisión y la validez.
    fecha_vencimiento: Mapped[date] = mapped_column(
        Computed("fecha_emision + validez_dias", persisted=True)
    )
    estado: Mapped[EstadoPresupuesto] = mapped_column(
        pg_enum(EstadoPresupuesto, "estado_presupuesto"),
        server_default=EstadoPresupuesto.VIGENTE.value,
    )
    observaciones: Mapped[str | None] = mapped_column(Text)
    # Para el link que se le manda al cliente: imposible de adivinar.
    token_publico: Mapped[str] = mapped_column(String(64), unique=True)
