"""consignaciones

Consignaciones (una por vehículo) con su historial de cambios del acuerdo. En la venta
de un consignado, la permuta puede quedar pendiente de que el dueño elija su destino:
la línea de pago guarda los datos del vehículo hasta entonces. Dos avisos nuevos para
el dueño: acuerdo pendiente y permuta pendiente.

Revision ID: b07c7ddeafbe
Revises: 2beafe5c7397
Create Date: 2026-12-12 12:01:11.173566

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b07c7ddeafbe"
down_revision: str | Sequence[str] | None = "2beafe5c7397"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Ya existe: lo creó la migración de vehículos.
MONEDA = postgresql.ENUM("ARS", "USD", name="moneda", create_type=False)
# Lo usan las dos tablas: se crea una vez, a mano.
TIPO_ACUERDO = postgresql.ENUM(
    "porcentaje", "monto_fijo", "precio_pactado", name="tipo_acuerdo", create_type=False
)
TABLAS = ("consignacion", "cambio_consignacion")
AVISOS_NUEVOS = ("acuerdo_pendiente", "permuta_pendiente")
AVISOS_ANTERIORES = ("costo_pendiente", "cambio_precio")
CHECK_PERMUTA = "ck_pago_venta_permuta_solo_en_permutas"
CHECK_PENDIENTE = "ck_pago_venta_permuta_pendiente_con_datos"


def upgrade() -> None:
    """Upgrade schema."""
    TIPO_ACUERDO.create(op.get_bind())
    op.create_table(
        "consignacion",
        sa.Column("agencia_id", sa.Uuid(), nullable=False),
        sa.Column("vehiculo_id", sa.Uuid(), nullable=False),
        sa.Column("consignante_id", sa.Uuid(), nullable=False),
        sa.Column("tipo_acuerdo", TIPO_ACUERDO, nullable=False),
        sa.Column("valor_acuerdo", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("moneda", MONEDA, nullable=True),
        sa.Column("fecha_inicio", sa.Date(), nullable=False),
        sa.Column(
            "estado",
            sa.Enum("vigente", "vendida", "retirada", name="estado_consignacion"),
            server_default="vigente",
            nullable=False,
        ),
        sa.Column("liquidado", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("fecha_liquidacion", sa.Date(), nullable=True),
        sa.Column("monto_liquidado", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("moneda_liquidacion", MONEDA, nullable=True),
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
            "(tipo_acuerdo = 'porcentaje') = (moneda IS NULL)",
            name=op.f("ck_consignacion_moneda_segun_acuerdo"),
        ),
        sa.CheckConstraint(
            "NOT liquidado OR estado = 'vendida'", name=op.f("ck_consignacion_liquida_lo_vendido")
        ),
        sa.CheckConstraint(
            "valor_acuerdo > 0 AND (tipo_acuerdo <> 'porcentaje' OR valor_acuerdo < 100)",
            name=op.f("ck_consignacion_valor_valido"),
        ),
        sa.CheckConstraint(
            "liquidado = (fecha_liquidacion IS NOT NULL) AND liquidado = (monto_liquidado IS NOT NULL) AND liquidado = (moneda_liquidacion IS NOT NULL)",
            name=op.f("ck_consignacion_liquidacion_completa"),
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "consignante_id"],
            ["cliente.agencia_id", "cliente.id"],
            name="fk_consignacion_consignante_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "vehiculo_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_consignacion_vehiculo_misma_agencia",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id"],
            ["agencia.id"],
            name=op.f("fk_consignacion_agencia_id_agencia"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_consignacion")),
        sa.UniqueConstraint("agencia_id", "id", name="uq_consignacion_agencia_id_id"),
        sa.UniqueConstraint("agencia_id", "vehiculo_id", name="uq_consignacion_vehiculo"),
    )
    op.create_index(
        op.f("ix_consignacion_agencia_id"), "consignacion", ["agencia_id"], unique=False
    )
    op.create_index(
        op.f("ix_consignacion_consignante_id"), "consignacion", ["consignante_id"], unique=False
    )
    op.create_index(op.f("ix_consignacion_estado"), "consignacion", ["estado"], unique=False)
    op.create_table(
        "cambio_consignacion",
        sa.Column("agencia_id", sa.Uuid(), nullable=False),
        sa.Column("consignacion_id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("tipo_acuerdo_anterior", TIPO_ACUERDO, nullable=False),
        sa.Column("valor_anterior", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("moneda_anterior", MONEDA, nullable=True),
        sa.Column("tipo_acuerdo_nuevo", TIPO_ACUERDO, nullable=False),
        sa.Column("valor_nuevo", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("moneda_nueva", MONEDA, nullable=True),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("motivo", sa.String(length=300), nullable=True),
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
            "(tipo_acuerdo_anterior = 'porcentaje') = (moneda_anterior IS NULL) AND (tipo_acuerdo_nuevo = 'porcentaje') = (moneda_nueva IS NULL)",
            name=op.f("ck_cambio_consignacion_moneda_segun_acuerdo"),
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "consignacion_id"],
            ["consignacion.agencia_id", "consignacion.id"],
            name="fk_cambio_consignacion_misma_agencia",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_cambio_consignacion_usuario_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id"],
            ["agencia.id"],
            name=op.f("fk_cambio_consignacion_agencia_id_agencia"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cambio_consignacion")),
    )
    op.create_index(
        op.f("ix_cambio_consignacion_agencia_id"),
        "cambio_consignacion",
        ["agencia_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_cambio_consignacion_consignacion_id"),
        "cambio_consignacion",
        ["consignacion_id"],
        unique=False,
    )
    op.add_column(
        "pago_venta",
        sa.Column("datos_permuta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.drop_constraint(op.f(CHECK_PERMUTA), "pago_venta", type_="check")
    op.create_check_constraint(
        op.f(CHECK_PERMUTA),
        "pago_venta",
        "tipo = 'permuta' OR (vehiculo_permuta_id IS NULL AND destino_permuta IS NULL"
        " AND datos_permuta IS NULL)",
    )
    op.create_check_constraint(
        op.f(CHECK_PENDIENTE),
        "pago_venta",
        "tipo <> 'permuta' OR destino_permuta IS NOT NULL OR datos_permuta IS NOT NULL",
    )

    # Valores nuevos del enum: se agregan, no se usan en esta misma transacción.
    for valor in AVISOS_NUEVOS:
        op.execute(f"ALTER TYPE tipo_notificacion ADD VALUE IF NOT EXISTS '{valor}'")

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
    # Postgres no saca valores de un enum: se rehace el tipo sin los avisos nuevos.
    nuevos = ", ".join(f"'{v}'" for v in AVISOS_NUEVOS)
    anteriores = ", ".join(f"'{v}'" for v in AVISOS_ANTERIORES)
    op.execute(f"DELETE FROM notificacion WHERE tipo::text IN ({nuevos})")
    op.execute("ALTER TYPE tipo_notificacion RENAME TO tipo_notificacion_viejo")
    op.execute(f"CREATE TYPE tipo_notificacion AS ENUM ({anteriores})")
    op.execute(
        "ALTER TABLE notificacion ALTER COLUMN tipo TYPE tipo_notificacion"
        " USING tipo::text::tipo_notificacion"
    )
    op.execute("DROP TYPE tipo_notificacion_viejo")

    op.drop_constraint(op.f(CHECK_PENDIENTE), "pago_venta", type_="check")
    op.drop_constraint(op.f(CHECK_PERMUTA), "pago_venta", type_="check")
    op.drop_column("pago_venta", "datos_permuta")
    op.create_check_constraint(
        op.f(CHECK_PERMUTA),
        "pago_venta",
        "tipo = 'permuta' OR (vehiculo_permuta_id IS NULL AND destino_permuta IS NULL)",
    )
    op.drop_index(op.f("ix_cambio_consignacion_consignacion_id"), table_name="cambio_consignacion")
    op.drop_index(op.f("ix_cambio_consignacion_agencia_id"), table_name="cambio_consignacion")
    op.drop_table("cambio_consignacion")
    op.drop_index(op.f("ix_consignacion_estado"), table_name="consignacion")
    op.drop_index(op.f("ix_consignacion_consignante_id"), table_name="consignacion")
    op.drop_index(op.f("ix_consignacion_agencia_id"), table_name="consignacion")
    op.drop_table("consignacion")
    op.execute("DROP TYPE estado_consignacion")
    op.execute("DROP TYPE tipo_acuerdo")
