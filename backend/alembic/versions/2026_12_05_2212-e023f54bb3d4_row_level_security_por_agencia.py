"""row level security por agencia

Aísla los datos de cada agencia dentro de PostgreSQL. Cada transacción de la API fija
la agencia de la sesión (app.agencia_id) y las políticas solo dejan ver y escribir filas
de esa agencia. Si no se fijó ninguna, app_agencia_actual() da NULL y no se ve nada:
ante un olvido en el código, la base falla cerrada.

Revision ID: e023f54bb3d4
Revises: 930f97386daf
Create Date: 2026-12-05 22:12:30

"""

from collections.abc import Sequence

from alembic import op

revision: str = "e023f54bb3d4"
down_revision: str | Sequence[str] | None = "930f97386daf"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Tabla -> columna que dice a qué agencia pertenece la fila.
TABLAS = {
    "agencia": "id",
    "sucursal": "agencia_id",
    "usuario": "agencia_id",
    "vehiculo": "agencia_id",
}


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION app_agencia_actual() RETURNS uuid
        LANGUAGE sql STABLE
        AS $$ SELECT nullif(current_setting('app.agencia_id', true), '')::uuid $$
    """)

    for tabla, columna in TABLAS.items():
        op.execute(f"ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY")
        # FORCE aplica las políticas también al dueño de la tabla (no a un superusuario).
        op.execute(f"ALTER TABLE {tabla} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY aislamiento_agencia ON {tabla}
            USING ({columna} = app_agencia_actual())
            WITH CHECK ({columna} = app_agencia_actual())
        """)


def downgrade() -> None:
    for tabla in TABLAS:
        op.execute(f"DROP POLICY IF EXISTS aislamiento_agencia ON {tabla}")
        op.execute(f"ALTER TABLE {tabla} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {tabla} DISABLE ROW LEVEL SECURITY")
    op.execute("DROP FUNCTION IF EXISTS app_agencia_actual()")
