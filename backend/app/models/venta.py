import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin
from app.models.enums import DestinoPermuta, EstadoVenta, Moneda, TipoPago, pg_enum


class Venta(IdMixin, TimestampMixin, Base):
    """La venta de un vehículo a un cliente, con el detalle de cómo se pagó (PagoVenta).

    Anularla no la borra: queda `anulada` y el vehículo vuelve al stock (decisión 3).
    """

    __tablename__ = "venta"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "vehiculo_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_venta_vehiculo_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "cliente_id"],
            ["cliente.agencia_id", "cliente.id"],
            name="fk_venta_cliente_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "sucursal_id"],
            ["sucursal.agencia_id", "sucursal.id"],
            name="fk_venta_sucursal_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_venta_usuario_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "presupuesto_id"],
            ["presupuesto.agencia_id", "presupuesto.id"],
            name="fk_venta_presupuesto_misma_agencia",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "sena_id"],
            ["sena.agencia_id", "sena.id"],
            name="fk_venta_sena_misma_agencia",
        ),
        # Para que las líneas de pago apunten a (agencia_id, venta_id).
        UniqueConstraint("agencia_id", "id", name="uq_venta_agencia_id_id"),
        # Un vehículo tiene como mucho una venta confirmada (decisión 3).
        Index(
            "uq_venta_confirmada_por_vehiculo",
            "agencia_id",
            "vehiculo_id",
            unique=True,
            postgresql_where=text("estado = 'confirmada'"),
        ),
        CheckConstraint("precio_final > 0", name="precio_final_positivo"),
        CheckConstraint("cotizacion_usd IS NULL OR cotizacion_usd > 0", name="cotizacion_positiva"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    sucursal_id: Mapped[uuid.UUID]
    vehiculo_id: Mapped[uuid.UUID] = mapped_column(index=True)
    cliente_id: Mapped[uuid.UUID] = mapped_column(index=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(index=True)  # vendedor de la venta
    presupuesto_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    # La seña que se aplicó. Si se anula la venta, vuelve a estar vigente.
    sena_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    precio_final: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moneda: Mapped[Moneda] = mapped_column(pg_enum(Moneda, "moneda"))
    # Pesos por dólar, cargada a mano por el vendedor (docs, sección 9).
    cotizacion_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    fecha: Mapped[date] = mapped_column(index=True)
    estado: Mapped[EstadoVenta] = mapped_column(
        pg_enum(EstadoVenta, "estado_venta"), server_default=EstadoVenta.CONFIRMADA.value
    )


class PagoVenta(IdMixin, TimestampMixin, Base):
    """Una línea de cómo se pagó la venta, con su moneda.

    Una permuta apunta al vehículo que entró al stock (si quedó para la agencia). Si
    quedó para el consignante, no entra al stock.
    """

    __tablename__ = "pago_venta"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "venta_id"],
            ["venta.agencia_id", "venta.id"],
            name="fk_pago_venta_misma_agencia",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["agencia_id", "vehiculo_permuta_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_pago_venta_vehiculo_permuta_misma_agencia",
        ),
        # Un vehículo entra al stock por una sola permuta.
        UniqueConstraint("vehiculo_permuta_id", name="uq_pago_venta_vehiculo_permuta"),
        CheckConstraint("monto > 0", name="monto_positivo"),
        CheckConstraint(
            "tipo = 'permuta' OR (vehiculo_permuta_id IS NULL AND destino_permuta IS NULL"
            " AND datos_permuta IS NULL)",
            name="permuta_solo_en_permutas",
        ),
        # Una permuta sin destino espera la decisión del dueño: guarda el vehículo.
        CheckConstraint(
            "tipo <> 'permuta' OR destino_permuta IS NOT NULL OR datos_permuta IS NOT NULL",
            name="permuta_pendiente_con_datos",
        ),
        # Si quedó para la agencia, entró al stock: tiene que apuntar a ese vehículo.
        CheckConstraint(
            "destino_permuta IS DISTINCT FROM 'agencia' OR vehiculo_permuta_id IS NOT NULL",
            name="permuta_de_la_agencia_con_vehiculo",
        ),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    venta_id: Mapped[uuid.UUID] = mapped_column(index=True)
    orden: Mapped[int] = mapped_column(SmallInteger)
    tipo: Mapped[TipoPago] = mapped_column(pg_enum(TipoPago, "tipo_pago"))
    monto: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moneda: Mapped[Moneda] = mapped_column(pg_enum(Moneda, "moneda"))
    detalle: Mapped[str | None] = mapped_column(String(300))  # banco, cuotas...
    vehiculo_permuta_id: Mapped[uuid.UUID | None]
    # En la venta de un consignado lo decide el dueño: hasta entonces queda vacío.
    destino_permuta: Mapped[DestinoPermuta | None] = mapped_column(
        pg_enum(DestinoPermuta, "destino_permuta")
    )
    # El vehículo de una permuta pendiente: entra al stock si el dueño elige agencia.
    datos_permuta: Mapped[dict | None] = mapped_column(JSONB)
