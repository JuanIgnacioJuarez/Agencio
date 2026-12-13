import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin
from app.models.enums import EstadoConsignacion, Moneda, TipoAcuerdo, pg_enum

# Un porcentaje no tiene moneda; un monto fijo o un precio pactado, sí.
_MONEDA_SEGUN_ACUERDO = "(tipo_acuerdo = 'porcentaje') = (moneda IS NULL)"


class Consignacion(IdMixin, TimestampMixin, Base):
    """El acuerdo con el dueño de un vehículo que la agencia vende por él (docs, sección 9).

    Guarda el acuerdo vigente; cada cambio queda en CambioConsignacion. Termina vendida
    (y después liquidada al consignante) o retirada.
    """

    __tablename__ = "consignacion"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "vehiculo_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_consignacion_vehiculo_misma_agencia",
            # Solo se borra con el vehículo, y el vehículo solo si no tiene ventas.
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "consignante_id"],
            ["cliente.agencia_id", "cliente.id"],
            name="fk_consignacion_consignante_misma_agencia",
        ),
        # Vehículo 0–1 Consignación.
        UniqueConstraint("agencia_id", "vehiculo_id", name="uq_consignacion_vehiculo"),
        # Para que los cambios apunten a (agencia_id, consignacion_id).
        UniqueConstraint("agencia_id", "id", name="uq_consignacion_agencia_id_id"),
        CheckConstraint(_MONEDA_SEGUN_ACUERDO, name="moneda_segun_acuerdo"),
        CheckConstraint(
            "valor_acuerdo > 0 AND (tipo_acuerdo <> 'porcentaje' OR valor_acuerdo < 100)",
            name="valor_valido",
        ),
        # La liquidación va completa o no va, y solo después de vender.
        CheckConstraint(
            "liquidado = (fecha_liquidacion IS NOT NULL)"
            " AND liquidado = (monto_liquidado IS NOT NULL)"
            " AND liquidado = (moneda_liquidacion IS NOT NULL)",
            name="liquidacion_completa",
        ),
        CheckConstraint("NOT liquidado OR estado = 'vendida'", name="liquida_lo_vendido"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    vehiculo_id: Mapped[uuid.UUID]
    consignante_id: Mapped[uuid.UUID] = mapped_column(index=True)  # un Cliente
    tipo_acuerdo: Mapped[TipoAcuerdo] = mapped_column(pg_enum(TipoAcuerdo, "tipo_acuerdo"))
    # Porcentaje para la agencia, monto fijo para la agencia o precio pactado para el dueño.
    valor_acuerdo: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moneda: Mapped[Moneda | None] = mapped_column(pg_enum(Moneda, "moneda"))
    fecha_inicio: Mapped[date]
    estado: Mapped[EstadoConsignacion] = mapped_column(
        pg_enum(EstadoConsignacion, "estado_consignacion"),
        server_default=EstadoConsignacion.VIGENTE.value,
        index=True,
    )
    liquidado: Mapped[bool] = mapped_column(server_default="false")
    fecha_liquidacion: Mapped[date | None]
    # Puede ser negativo: si se quedó una permuta que vale más que su parte, debe él.
    monto_liquidado: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    moneda_liquidacion: Mapped[Moneda | None] = mapped_column(pg_enum(Moneda, "moneda"))


class CambioConsignacion(IdMixin, TimestampMixin, Base):
    """Un cambio del acuerdo: cómo estaba, cómo quedó, quién y por qué."""

    __tablename__ = "cambio_consignacion"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "consignacion_id"],
            ["consignacion.agencia_id", "consignacion.id"],
            name="fk_cambio_consignacion_misma_agencia",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_cambio_consignacion_usuario_misma_agencia",
        ),
        CheckConstraint(
            "(tipo_acuerdo_anterior = 'porcentaje') = (moneda_anterior IS NULL)"
            " AND (tipo_acuerdo_nuevo = 'porcentaje') = (moneda_nueva IS NULL)",
            name="moneda_segun_acuerdo",
        ),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    consignacion_id: Mapped[uuid.UUID] = mapped_column(index=True)
    usuario_id: Mapped[uuid.UUID]
    tipo_acuerdo_anterior: Mapped[TipoAcuerdo] = mapped_column(pg_enum(TipoAcuerdo, "tipo_acuerdo"))
    valor_anterior: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moneda_anterior: Mapped[Moneda | None] = mapped_column(pg_enum(Moneda, "moneda"))
    tipo_acuerdo_nuevo: Mapped[TipoAcuerdo] = mapped_column(pg_enum(TipoAcuerdo, "tipo_acuerdo"))
    valor_nuevo: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moneda_nueva: Mapped[Moneda | None] = mapped_column(pg_enum(Moneda, "moneda"))
    fecha: Mapped[date]
    motivo: Mapped[str | None] = mapped_column(String(300))
