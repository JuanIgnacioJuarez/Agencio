"""Historial de un vehículo: traslados entre sucursales y cambios de precio.

Son registros que no se editan: cada fila dice qué pasó, quién y cuándo (creado_en).
Si el vehículo se borra de verdad, su historial se borra con él.
"""

import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin
from app.models.enums import Moneda, pg_enum


class MovimientoVehiculo(IdMixin, TimestampMixin, Base):
    """Un traslado de sucursal."""

    __tablename__ = "movimiento_vehiculo"
    __table_args__ = (
        # Claves compuestas: todo lo referenciado es de la misma agencia.
        ForeignKeyConstraint(
            ["agencia_id", "vehiculo_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_movimiento_vehiculo_misma_agencia",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "sucursal_origen_id"],
            ["sucursal.agencia_id", "sucursal.id"],
            name="fk_movimiento_origen_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "sucursal_destino_id"],
            ["sucursal.agencia_id", "sucursal.id"],
            name="fk_movimiento_destino_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_movimiento_usuario_misma_agencia",
        ),
        CheckConstraint(
            "sucursal_origen_id <> sucursal_destino_id", name="origen_distinto_destino"
        ),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    vehiculo_id: Mapped[uuid.UUID] = mapped_column(index=True)
    sucursal_origen_id: Mapped[uuid.UUID]
    sucursal_destino_id: Mapped[uuid.UUID]
    usuario_id: Mapped[uuid.UUID]  # quién lo trasladó


class CambioPrecio(IdMixin, TimestampMixin, Base):
    """Un cambio del precio de venta (o de su moneda)."""

    __tablename__ = "cambio_precio"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "vehiculo_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_cambio_precio_vehiculo_misma_agencia",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_cambio_precio_usuario_misma_agencia",
        ),
        CheckConstraint(
            "precio_anterior IS DISTINCT FROM precio_nuevo "
            "OR moneda_anterior IS DISTINCT FROM moneda_nueva",
            name="algo_cambio",
        ),
        CheckConstraint("precio_anterior >= 0 AND precio_nuevo >= 0", name="montos_positivos"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    vehiculo_id: Mapped[uuid.UUID] = mapped_column(index=True)
    usuario_id: Mapped[uuid.UUID]  # quién lo cambió
    # Cada precio con su moneda: un cambio de ARS a USD no se puede leer con una sola.
    precio_anterior: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moneda_anterior: Mapped[Moneda] = mapped_column(pg_enum(Moneda, "moneda"))
    precio_nuevo: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moneda_nueva: Mapped[Moneda] = mapped_column(pg_enum(Moneda, "moneda"))
