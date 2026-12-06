"""rol de la app

Crea el rol con el que se conecta la API. No es dueño de las tablas, no es superusuario
y no puede saltarse Row-Level Security: solo lee y escribe filas de la agencia de la sesión.

El rol se crea sin LOGIN y sin contraseña: eso se configura fuera de las migraciones,
porque la contraseña es un secreto (ver README).

Revision ID: 31f2773adde8
Revises:
Create Date: 2026-12-05 22:11:58

"""

from collections.abc import Sequence

from alembic import op

revision: str = "31f2773adde8"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROL_APP = "agencio_app"


def upgrade() -> None:
    # Los roles son de todo el servidor (no de una base), así que puede existir ya
    # si otra base del mismo servidor (por ejemplo, la de tests) lo creó antes.
    op.execute(f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{ROL_APP}') THEN
                CREATE ROLE {ROL_APP} NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
            END IF;
        END
        $$;
    """)
    op.execute(f"GRANT USAGE ON SCHEMA public TO {ROL_APP}")
    # Toda tabla que creen las próximas migraciones queda disponible para la app.
    # alembic_version ya existe en este punto, así que no recibe estos permisos.
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {ROL_APP}"
    )
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO {ROL_APP}"
    )


def downgrade() -> None:
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        f"REVOKE USAGE, SELECT ON SEQUENCES FROM {ROL_APP}"
    )
    op.execute(
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        f"REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLES FROM {ROL_APP}"
    )
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {ROL_APP}")
    # El rol no se borra: puede estar en uso por otra base del mismo servidor.
