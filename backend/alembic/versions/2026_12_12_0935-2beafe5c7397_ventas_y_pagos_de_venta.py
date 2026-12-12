"""ventas y pagos de venta

Ventas (como mucho una confirmada por vehículo) y sus líneas de pago, cada una con su
moneda. Una línea de permuta apunta al vehículo que entró al stock.

Revision ID: 2beafe5c7397
Revises: 8bad54491d79
Create Date: 2026-12-12 09:35:22.530279

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2beafe5c7397"
down_revision: str | Sequence[str] | None = "8bad54491d79"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Ya existen: los crearon las migraciones de vehículos y de señas.
MONEDA = postgresql.ENUM("ARS", "USD", name="moneda", create_type=False)
TIPO_PAGO = postgresql.ENUM(
    "contado",
    "transferencia",
    "financiado",
    "permuta",
    "sena",
    name="tipo_pago",
    create_type=False,
)
TABLAS = ("venta", "pago_venta")


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "venta",
        sa.Column("agencia_id", sa.Uuid(), nullable=False),
        sa.Column("sucursal_id", sa.Uuid(), nullable=False),
        sa.Column("vehiculo_id", sa.Uuid(), nullable=False),
        sa.Column("cliente_id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("presupuesto_id", sa.Uuid(), nullable=True),
        sa.Column("sena_id", sa.Uuid(), nullable=True),
        sa.Column("precio_final", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("moneda", MONEDA, nullable=False),
        sa.Column("cotizacion_usd", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum("confirmada", "anulada", name="estado_venta"),
            server_default="confirmada",
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "cotizacion_usd IS NULL OR cotizacion_usd > 0",
            name=op.f("ck_venta_cotizacion_positiva"),
        ),
        sa.CheckConstraint("precio_final > 0", name=op.f("ck_venta_precio_final_positivo")),
        sa.ForeignKeyConstraint(
            ["agencia_id", "cliente_id"],
            ["cliente.agencia_id", "cliente.id"],
            name="fk_venta_cliente_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "presupuesto_id"],
            ["presupuesto.agencia_id", "presupuesto.id"],
            name="fk_venta_presupuesto_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "sena_id"],
            ["sena.agencia_id", "sena.id"],
            name="fk_venta_sena_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "sucursal_id"],
            ["sucursal.agencia_id", "sucursal.id"],
            name="fk_venta_sucursal_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_venta_usuario_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "vehiculo_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_venta_vehiculo_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id"],
            ["agencia.id"],
            name=op.f("fk_venta_agencia_id_agencia"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_venta")),
        sa.UniqueConstraint("agencia_id", "id", name="uq_venta_agencia_id_id"),
    )
    op.create_index(op.f("ix_venta_agencia_id"), "venta", ["agencia_id"], unique=False)
    op.create_index(op.f("ix_venta_cliente_id"), "venta", ["cliente_id"], unique=False)
    op.create_index(op.f("ix_venta_fecha"), "venta", ["fecha"], unique=False)
    op.create_index(op.f("ix_venta_presupuesto_id"), "venta", ["presupuesto_id"], unique=False)
    op.create_index(op.f("ix_venta_sena_id"), "venta", ["sena_id"], unique=False)
    op.create_index(op.f("ix_venta_usuario_id"), "venta", ["usuario_id"], unique=False)
    op.create_index(op.f("ix_venta_vehiculo_id"), "venta", ["vehiculo_id"], unique=False)
    op.create_index(
        "uq_venta_confirmada_por_vehiculo",
        "venta",
        ["agencia_id", "vehiculo_id"],
        unique=True,
        postgresql_where=sa.text("estado = 'confirmada'"),
    )
    op.create_table(
        "pago_venta",
        sa.Column("agencia_id", sa.Uuid(), nullable=False),
        sa.Column("venta_id", sa.Uuid(), nullable=False),
        sa.Column("orden", sa.SmallInteger(), nullable=False),
        sa.Column("tipo", TIPO_PAGO, nullable=False),
        sa.Column("monto", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("moneda", MONEDA, nullable=False),
        sa.Column("detalle", sa.String(length=300), nullable=True),
        sa.Column("vehiculo_permuta_id", sa.Uuid(), nullable=True),
        sa.Column(
            "destino_permuta",
            sa.Enum("agencia", "consignante", name="destino_permuta"),
            nullable=True,
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "destino_permuta IS DISTINCT FROM 'agencia' OR vehiculo_permuta_id IS NOT NULL",
            name=op.f("ck_pago_venta_permuta_de_la_agencia_con_vehiculo"),
        ),
        sa.CheckConstraint(
            "tipo = 'permuta' OR (vehiculo_permuta_id IS NULL AND destino_permuta IS NULL)",
            name=op.f("ck_pago_venta_permuta_solo_en_permutas"),
        ),
        sa.CheckConstraint("monto > 0", name=op.f("ck_pago_venta_monto_positivo")),
        sa.ForeignKeyConstraint(
            ["agencia_id", "vehiculo_permuta_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_pago_venta_vehiculo_permuta_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "venta_id"],
            ["venta.agencia_id", "venta.id"],
            name="fk_pago_venta_misma_agencia",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id"],
            ["agencia.id"],
            name=op.f("fk_pago_venta_agencia_id_agencia"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pago_venta")),
        sa.UniqueConstraint("vehiculo_permuta_id", name="uq_pago_venta_vehiculo_permuta"),
    )
    op.create_index(op.f("ix_pago_venta_agencia_id"), "pago_venta", ["agencia_id"], unique=False)
    op.create_index(op.f("ix_pago_venta_venta_id"), "pago_venta", ["venta_id"], unique=False)

    # Toda tabla con datos de una agencia lleva RLS (lo verifica tests/test_rol_app.py).
    for tabla in TABLAS:
        op.execute(f"ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {tabla} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY aislamiento_agencia ON {tabla}
            USING (agencia_id = app_agencia_actual())
            WITH CHECK (agencia_id = app_agencia_actual())
        """)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_pago_venta_venta_id"), table_name="pago_venta")
    op.drop_index(op.f("ix_pago_venta_agencia_id"), table_name="pago_venta")
    op.drop_table("pago_venta")
    op.drop_index(
        "uq_venta_confirmada_por_vehiculo",
        table_name="venta",
        postgresql_where=sa.text("estado = 'confirmada'"),
    )
    op.drop_index(op.f("ix_venta_vehiculo_id"), table_name="venta")
    op.drop_index(op.f("ix_venta_usuario_id"), table_name="venta")
    op.drop_index(op.f("ix_venta_sena_id"), table_name="venta")
    op.drop_index(op.f("ix_venta_presupuesto_id"), table_name="venta")
    op.drop_index(op.f("ix_venta_fecha"), table_name="venta")
    op.drop_index(op.f("ix_venta_cliente_id"), table_name="venta")
    op.drop_index(op.f("ix_venta_agencia_id"), table_name="venta")
    op.drop_table("venta")
    op.execute("DROP TYPE destino_permuta")
    op.execute("DROP TYPE estado_venta")
