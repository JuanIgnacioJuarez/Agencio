import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Computed,
    FetchedValue,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin
from app.models.enums import EstadoPresupuesto, Moneda, TipoPago, pg_enum


class Presupuesto(IdMixin, TimestampMixin, Base):
    """Oferta de un vehículo a un cliente, con precio y días de validez.

    Si el vehículo está señado, lleva la seña del cliente, que se descuenta del saldo.
    Puede detallar cómo se paga (PagoPresupuesto).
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
        ForeignKeyConstraint(
            ["agencia_id", "sena_id"],
            ["sena.agencia_id", "sena.id"],
            name="fk_presupuesto_sena_misma_agencia",
        ),
        # Para que las líneas de pago apunten a (agencia_id, presupuesto_id).
        UniqueConstraint("agencia_id", "id", name="uq_presupuesto_agencia_id_id"),
        CheckConstraint("precio >= 0", name="precio_positivo"),
        CheckConstraint("cotizacion_usd IS NULL OR cotizacion_usd > 0", name="cotizacion_positiva"),
        CheckConstraint("validez_dias BETWEEN 1 AND 90", name="validez_razonable"),
        UniqueConstraint("agencia_id", "numero", name="uq_presupuesto_numero"),
        CheckConstraint("numero > 0", name="numero_positivo"),
    )
    # Trae el número que asigna el trigger en el mismo INSERT (RETURNING).
    __mapper_args__ = {"eager_defaults": True}

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    # Correlativo por agencia. Lo asigna un trigger de la base (migración 5d1e7a2c9f30).
    numero: Mapped[int] = mapped_column(server_default=FetchedValue())
    sucursal_id: Mapped[uuid.UUID]
    vehiculo_id: Mapped[uuid.UUID] = mapped_column(index=True)
    cliente_id: Mapped[uuid.UUID] = mapped_column(index=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(index=True)  # vendedor que lo armó
    sena_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    precio: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moneda: Mapped[Moneda] = mapped_column(pg_enum(Moneda, "moneda"))
    # Pesos por dólar, cargada a mano. Obligatoria si la seña o algún pago está en otra
    # moneda que el precio (decisión 2).
    cotizacion_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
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


class PagoPresupuesto(IdMixin, TimestampMixin, Base):
    """Una línea de la forma de pago propuesta, con su moneda."""

    __tablename__ = "pago_presupuesto"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "presupuesto_id"],
            ["presupuesto.agencia_id", "presupuesto.id"],
            name="fk_pago_presupuesto_misma_agencia",
            ondelete="CASCADE",
        ),
        CheckConstraint("monto > 0", name="monto_positivo"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    presupuesto_id: Mapped[uuid.UUID] = mapped_column(index=True)
    # Las líneas se cargan juntas (mismo creado_en): el orden se guarda aparte.
    orden: Mapped[int] = mapped_column(SmallInteger)
    tipo: Mapped[TipoPago] = mapped_column(pg_enum(TipoPago, "tipo_pago"))
    monto: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moneda: Mapped[Moneda] = mapped_column(pg_enum(Moneda, "moneda"))
    # Banco, cuotas, el auto que se entrega en permuta...
    detalle: Mapped[str | None] = mapped_column(String(300))
