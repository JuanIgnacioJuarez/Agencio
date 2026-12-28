"""importacion de stock

Revision ID: 6b5556415f77
Revises: 5d1e7a2c9f30
Create Date: 2026-12-24 10:47:55.102452

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "6b5556415f77"
down_revision: str | Sequence[str] | None = "5d1e7a2c9f30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "importacion",
        sa.Column("agencia_id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("sucursal_id", sa.Uuid(), nullable=False),
        sa.Column("archivo", sa.String(length=200), nullable=False),
        sa.Column("columnas", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "moneda_precio",
            postgresql.ENUM("ARS", "USD", name="moneda", create_type=False),
            nullable=True,
        ),
        sa.Column(
            "moneda_costo",
            postgresql.ENUM("ARS", "USD", name="moneda", create_type=False),
            nullable=True,
        ),
        sa.Column("avisos", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["agencia_id", "sucursal_id"],
            ["sucursal.agencia_id", "sucursal.id"],
            name="fk_importacion_sucursal_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_importacion_usuario_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id"],
            ["agencia.id"],
            name=op.f("fk_importacion_agencia_id_agencia"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_importacion")),
        sa.UniqueConstraint("agencia_id", "id", name="uq_importacion_agencia_id_id"),
    )
    op.create_index(op.f("ix_importacion_agencia_id"), "importacion", ["agencia_id"], unique=False)
    op.create_table(
        "importacion_fila",
        sa.Column("agencia_id", sa.Uuid(), nullable=False),
        sa.Column("importacion_id", sa.Uuid(), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column("original", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("datos", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "avisos", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False
        ),
        sa.Column(
            "estado",
            sa.Enum(
                "pendiente",
                "en_revision",
                "descartada",
                "importada",
                name="estado_fila_importacion",
            ),
            server_default="pendiente",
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
        sa.ForeignKeyConstraint(
            ["agencia_id", "importacion_id"],
            ["importacion.agencia_id", "importacion.id"],
            name="fk_importacion_fila_misma_agencia",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id"],
            ["agencia.id"],
            name=op.f("fk_importacion_fila_agencia_id_agencia"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_importacion_fila")),
        sa.UniqueConstraint("importacion_id", "numero", name="uq_importacion_fila_numero"),
    )
    op.create_index(
        op.f("ix_importacion_fila_agencia_id"), "importacion_fila", ["agencia_id"], unique=False
    )

    # Toda tabla con datos de una agencia lleva RLS (lo verifica tests/test_rol_app.py).
    for tabla in ("importacion", "importacion_fila"):
        op.execute(f"ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {tabla} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY aislamiento_agencia ON {tabla}
            USING (agencia_id = app_agencia_actual())
            WITH CHECK (agencia_id = app_agencia_actual())
        """)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_importacion_fila_agencia_id"), table_name="importacion_fila")
    op.drop_table("importacion_fila")
    op.drop_index(op.f("ix_importacion_agencia_id"), table_name="importacion")
    op.drop_table("importacion")
    op.execute("DROP TYPE estado_fila_importacion")
