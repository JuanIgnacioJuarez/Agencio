"""senas y pagos de presupuesto

Señas (una vigente por vehículo), líneas de pago del presupuesto y, en el presupuesto,
la seña que se descuenta y la cotización del dólar.

El link público del presupuesto pasa a mostrar la seña y la forma de pago: el rol
agencio_link recibe permiso sobre esas columnas, con políticas que solo dejan ver la
seña y los pagos del presupuesto del token.

Revision ID: 8bad54491d79
Revises: 59380f35e46a
Create Date: 2026-12-12 09:10:17.688077

"""

import importlib.util
from collections.abc import Sequence
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "8bad54491d79"
down_revision: str | Sequence[str] | None = "59380f35e46a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Ya existe: lo creó la migración de vehículos.
MONEDA = postgresql.ENUM("ARS", "USD", name="moneda", create_type=False)
TABLAS = ("sena", "pago_presupuesto")

ROL_APP = "agencio_app"
ROL_LINK = "agencio_link"
FUNCION_LINK = "publico_presupuesto(text)"
PERMISOS_LINK = {
    "presupuesto": "sena_id, cotizacion_usd",
    "sena": "id, agencia_id, monto, moneda",
    "pago_presupuesto": "id, agencia_id, presupuesto_id, orden, tipo, monto, moneda, detalle",
}
POLITICAS_LINK = {
    # Cada subconsulta pasa por la política de presupuesto: solo lo del token pedido.
    "sena": "EXISTS (SELECT 1 FROM presupuesto p WHERE p.sena_id = sena.id)",
    "pago_presupuesto": (
        "EXISTS (SELECT 1 FROM presupuesto p WHERE p.id = pago_presupuesto.presupuesto_id)"
    ),
}

_CAMPOS_VEHICULO_SQL = """
    v.id, v.tipo_vehiculo, v.marca, v.modelo, v.version, v.anio, v.kilometraje,
    v.combustible, v.transmision, v.carroceria, v.cilindrada, v.color, v.color_detalle,
    v.precio, v.moneda_precio"""
_COLUMNAS_VEHICULO_RETORNO = """
    id uuid, tipo_vehiculo tipo_vehiculo, marca varchar, modelo varchar, version varchar,
    anio smallint, kilometraje integer, combustible combustible, transmision transmision,
    carroceria carroceria, cilindrada integer, color color, color_detalle varchar,
    precio numeric, moneda_precio moneda"""


def _funcion_del_link() -> None:
    """La del paso 1 más la seña, la cotización y las líneas de pago."""
    op.execute(f"""
        CREATE FUNCTION publico_presupuesto(p_token text)
        RETURNS TABLE (
            presupuesto_precio numeric, presupuesto_moneda moneda, fecha_emision date,
            fecha_vencimiento date, presupuesto_estado estado_presupuesto,
            observaciones text, cliente_nombre varchar,
            vendedor_nombre varchar, estado_vehiculo estado_vehiculo,
            {_COLUMNAS_VEHICULO_RETORNO},
            sucursal_nombre varchar, sucursal_direccion varchar, whatsapp varchar,
            agencia_nombre varchar, agencia_slug varchar, agencia_logo_ruta varchar,
            agencia_pausada boolean, fotos text[],
            cotizacion_usd numeric, con_sena boolean, sena_monto numeric, sena_moneda moneda,
            pagos jsonb
        )
        LANGUAGE plpgsql VOLATILE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        BEGIN
            PERFORM set_config('app.token_presupuesto', coalesce(p_token, ''), true);
            RETURN QUERY
                SELECT p.precio, p.moneda, p.fecha_emision, p.fecha_vencimiento, p.estado,
                       p.observaciones::text, c.nombre, u.nombre, v.estado,
                       {_CAMPOS_VEHICULO_SQL},
                       s.nombre, s.direccion,
                       coalesce(nullif(s.whatsapp, ''), a.whatsapp)::varchar,
                       a.nombre, a.slug, a.logo_ruta,
                       a.estado_suscripcion IN ('solo_lectura', 'cancelada'),
                       ARRAY(
                           SELECT f.ruta::text FROM foto_vehiculo f
                           WHERE f.vehiculo_id = v.id
                           ORDER BY f.es_portada DESC, f.orden, f.id
                       ),
                       p.cotizacion_usd, p.sena_id IS NOT NULL, se.monto, se.moneda,
                       coalesce((
                           SELECT jsonb_agg(
                               jsonb_build_object(
                                   'tipo', pp.tipo, 'monto', pp.monto::text,
                                   'moneda', pp.moneda, 'detalle', pp.detalle
                               )
                               ORDER BY pp.orden
                           )
                           FROM pago_presupuesto pp WHERE pp.presupuesto_id = p.id
                       ), '[]'::jsonb)
                FROM presupuesto p
                JOIN vehiculo v ON v.id = p.vehiculo_id
                JOIN cliente c ON c.id = p.cliente_id
                JOIN usuario u ON u.id = p.usuario_id
                JOIN sucursal s ON s.id = p.sucursal_id
                JOIN agencia a ON a.id = p.agencia_id
                LEFT JOIN sena se ON se.id = p.sena_id
                WHERE p.token_publico = p_token;
            -- El token no queda fijado para el resto de la transacción.
            PERFORM set_config('app.token_presupuesto', '', true);
        END
        $$
    """)


def _asignar_funcion_del_link() -> None:
    # Para ser dueño de una función, el rol necesita CREATE en el schema en ese momento.
    op.execute(f"GRANT CREATE ON SCHEMA public TO {ROL_LINK}")
    op.execute(f"ALTER FUNCTION {FUNCION_LINK} OWNER TO {ROL_LINK}")
    op.execute(f"REVOKE CREATE ON SCHEMA public FROM {ROL_LINK}")
    op.execute(f"REVOKE ALL ON FUNCTION {FUNCION_LINK} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {FUNCION_LINK} TO {ROL_APP}")


def _migracion_del_paso_1():
    """La migración anterior que creó la función del link, para restaurarla al bajar."""
    archivo = next(Path(__file__).parent.glob("*b7c1d2e3f4a5_*.py"))
    spec = importlib.util.spec_from_file_location("migracion_panel_publico", archivo)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def upgrade() -> None:
    op.create_table(
        "sena",
        sa.Column("agencia_id", sa.Uuid(), nullable=False),
        sa.Column("vehiculo_id", sa.Uuid(), nullable=False),
        sa.Column("cliente_id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("monto", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("moneda", MONEDA, nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("vencimiento_dias", sa.SmallInteger(), nullable=False),
        sa.Column(
            "fecha_vencimiento",
            sa.Date(),
            sa.Computed("fecha + vencimiento_dias", persisted=True),
            nullable=False,
        ),
        sa.Column(
            "estado",
            sa.Enum("vigente", "aplicada", "devuelta", "perdida", name="estado_sena"),
            server_default="vigente",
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
        sa.CheckConstraint("monto > 0", name=op.f("ck_sena_monto_positivo")),
        sa.CheckConstraint(
            "vencimiento_dias BETWEEN 1 AND 90", name=op.f("ck_sena_vencimiento_razonable")
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "cliente_id"],
            ["cliente.agencia_id", "cliente.id"],
            name="fk_sena_cliente_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "usuario_id"],
            ["usuario.agencia_id", "usuario.id"],
            name="fk_sena_usuario_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id", "vehiculo_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_sena_vehiculo_misma_agencia",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id"],
            ["agencia.id"],
            name=op.f("fk_sena_agencia_id_agencia"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sena")),
        sa.UniqueConstraint("agencia_id", "id", name="uq_sena_agencia_id_id"),
    )
    op.create_index(op.f("ix_sena_agencia_id"), "sena", ["agencia_id"], unique=False)
    op.create_index(op.f("ix_sena_cliente_id"), "sena", ["cliente_id"], unique=False)
    op.create_index(op.f("ix_sena_usuario_id"), "sena", ["usuario_id"], unique=False)
    op.create_index(op.f("ix_sena_vehiculo_id"), "sena", ["vehiculo_id"], unique=False)
    op.create_index(
        "uq_sena_vigente_por_vehiculo",
        "sena",
        ["agencia_id", "vehiculo_id"],
        unique=True,
        postgresql_where=sa.text("estado = 'vigente'"),
    )

    # Antes que pago_presupuesto: su clave foránea usa esta restricción única.
    op.add_column("presupuesto", sa.Column("sena_id", sa.Uuid(), nullable=True))
    op.add_column(
        "presupuesto",
        sa.Column("cotizacion_usd", sa.Numeric(precision=12, scale=2), nullable=True),
    )
    op.create_index(op.f("ix_presupuesto_sena_id"), "presupuesto", ["sena_id"], unique=False)
    op.create_unique_constraint("uq_presupuesto_agencia_id_id", "presupuesto", ["agencia_id", "id"])
    op.create_foreign_key(
        "fk_presupuesto_sena_misma_agencia",
        "presupuesto",
        "sena",
        ["agencia_id", "sena_id"],
        ["agencia_id", "id"],
    )
    op.create_check_constraint(
        op.f("ck_presupuesto_cotizacion_positiva"),
        "presupuesto",
        "cotizacion_usd IS NULL OR cotizacion_usd > 0",
    )

    op.create_table(
        "pago_presupuesto",
        sa.Column("agencia_id", sa.Uuid(), nullable=False),
        sa.Column("presupuesto_id", sa.Uuid(), nullable=False),
        sa.Column("orden", sa.SmallInteger(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum("contado", "transferencia", "financiado", "permuta", "sena", name="tipo_pago"),
            nullable=False,
        ),
        sa.Column("monto", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("moneda", MONEDA, nullable=False),
        sa.Column("detalle", sa.String(length=300), nullable=True),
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
        sa.CheckConstraint("monto > 0", name=op.f("ck_pago_presupuesto_monto_positivo")),
        sa.ForeignKeyConstraint(
            ["agencia_id", "presupuesto_id"],
            ["presupuesto.agencia_id", "presupuesto.id"],
            name="fk_pago_presupuesto_misma_agencia",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["agencia_id"],
            ["agencia.id"],
            name=op.f("fk_pago_presupuesto_agencia_id_agencia"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pago_presupuesto")),
    )
    op.create_index(
        op.f("ix_pago_presupuesto_agencia_id"), "pago_presupuesto", ["agencia_id"], unique=False
    )
    op.create_index(
        op.f("ix_pago_presupuesto_presupuesto_id"),
        "pago_presupuesto",
        ["presupuesto_id"],
        unique=False,
    )

    # Toda tabla con datos de una agencia lleva RLS (lo verifica tests/test_rol_app.py).
    for tabla in TABLAS:
        op.execute(f"ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {tabla} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY aislamiento_agencia ON {tabla}
            USING (agencia_id = app_agencia_actual())
            WITH CHECK (agencia_id = app_agencia_actual())
        """)

    # Link público: permisos y políticas nuevas, y la función con la seña y los pagos.
    for tabla, columnas in PERMISOS_LINK.items():
        op.execute(f"GRANT SELECT ({columnas}) ON {tabla} TO {ROL_LINK}")
    for tabla, condicion in POLITICAS_LINK.items():
        op.execute(
            f"CREATE POLICY {ROL_LINK} ON {tabla} FOR SELECT TO {ROL_LINK} USING ({condicion})"
        )
    op.execute(f"DROP FUNCTION {FUNCION_LINK}")
    _funcion_del_link()
    _asignar_funcion_del_link()


def downgrade() -> None:
    op.execute(f"DROP FUNCTION {FUNCION_LINK}")
    _migracion_del_paso_1()._funcion_del_link()
    _asignar_funcion_del_link()
    for tabla in POLITICAS_LINK:
        op.execute(f"DROP POLICY IF EXISTS {ROL_LINK} ON {tabla}")
    for tabla, columnas in PERMISOS_LINK.items():
        op.execute(f"REVOKE SELECT ({columnas}) ON {tabla} FROM {ROL_LINK}")

    op.drop_index(op.f("ix_pago_presupuesto_presupuesto_id"), table_name="pago_presupuesto")
    op.drop_index(op.f("ix_pago_presupuesto_agencia_id"), table_name="pago_presupuesto")
    op.drop_table("pago_presupuesto")
    op.drop_constraint(op.f("ck_presupuesto_cotizacion_positiva"), "presupuesto", type_="check")
    op.drop_constraint("fk_presupuesto_sena_misma_agencia", "presupuesto", type_="foreignkey")
    op.drop_constraint("uq_presupuesto_agencia_id_id", "presupuesto", type_="unique")
    op.drop_index(op.f("ix_presupuesto_sena_id"), table_name="presupuesto")
    op.drop_column("presupuesto", "cotizacion_usd")
    op.drop_column("presupuesto", "sena_id")
    op.drop_index(
        "uq_sena_vigente_por_vehiculo",
        table_name="sena",
        postgresql_where=sa.text("estado = 'vigente'"),
    )
    op.drop_index(op.f("ix_sena_vehiculo_id"), table_name="sena")
    op.drop_index(op.f("ix_sena_usuario_id"), table_name="sena")
    op.drop_index(op.f("ix_sena_cliente_id"), table_name="sena")
    op.drop_index(op.f("ix_sena_agencia_id"), table_name="sena")
    op.drop_table("sena")
    op.execute("DROP TYPE IF EXISTS tipo_pago")
    op.execute("DROP TYPE IF EXISTS estado_sena")
