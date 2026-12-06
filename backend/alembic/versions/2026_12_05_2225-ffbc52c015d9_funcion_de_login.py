"""funcion de login

El login tiene que encontrar al usuario por email antes de saber de qué agencia es,
y RLS no deja ver ningún usuario sin agencia fijada. Para eso hay una sola puerta,
acotada al máximo:

- El rol agencio_auth (sin login, sin BYPASSRLS) solo puede leer las columnas de
  usuario que necesita el login, a través de una política que aplica solo a él.
- La función auth_buscar_usuario(email) corre como agencio_auth (SECURITY DEFINER)
  y devuelve como mucho una fila: la del email pedido.
- La app (agencio_app) solo puede ejecutar esa función; no puede convertirse en
  agencio_auth ni leer usuario de otra agencia por otro camino.

No depende de que el dueño de las tablas sea superusuario, así funciona igual en
local y en Render.

Revision ID: ffbc52c015d9
Revises: e023f54bb3d4
Create Date: 2026-12-05 22:25:00

"""

from collections.abc import Sequence

from alembic import op

revision: str = "ffbc52c015d9"
down_revision: str | Sequence[str] | None = "e023f54bb3d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROL_AUTH = "agencio_auth"
ROL_APP = "agencio_app"
COLUMNAS_LOGIN = "id, agencia_id, email, password_hash, rol, activo, debe_cambiar_password"


def upgrade() -> None:
    op.execute(f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{ROL_AUTH}') THEN
                CREATE ROLE {ROL_AUTH} NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
            END IF;
        END
        $$;
    """)
    # Quien corre la migración tiene que poder asignarle la función a agencio_auth.
    op.execute(f"GRANT {ROL_AUTH} TO CURRENT_USER")
    op.execute(f"GRANT USAGE ON SCHEMA public TO {ROL_AUTH}")
    op.execute(f"GRANT SELECT ({COLUMNAS_LOGIN}) ON usuario TO {ROL_AUTH}")
    op.execute(f"CREATE POLICY login_por_email ON usuario FOR SELECT TO {ROL_AUTH} USING (true)")

    op.execute("""
        CREATE FUNCTION auth_buscar_usuario(p_email text)
        RETURNS TABLE (
            id uuid,
            agencia_id uuid,
            password_hash varchar,
            rol rol,
            activo boolean,
            debe_cambiar_password boolean
        )
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT u.id, u.agencia_id, u.password_hash, u.rol, u.activo, u.debe_cambiar_password
            FROM usuario u
            WHERE lower(u.email) = lower(p_email)
        $$
    """)
    # Para ser dueño de una función, el rol necesita CREATE en el schema en ese momento.
    op.execute(f"GRANT CREATE ON SCHEMA public TO {ROL_AUTH}")
    op.execute(f"ALTER FUNCTION auth_buscar_usuario(text) OWNER TO {ROL_AUTH}")
    op.execute(f"REVOKE CREATE ON SCHEMA public FROM {ROL_AUTH}")

    op.execute("REVOKE ALL ON FUNCTION auth_buscar_usuario(text) FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION auth_buscar_usuario(text) TO {ROL_APP}")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS auth_buscar_usuario(text)")
    op.execute("DROP POLICY IF EXISTS login_por_email ON usuario")
    op.execute(f"REVOKE SELECT ({COLUMNAS_LOGIN}) ON usuario FROM {ROL_AUTH}")
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {ROL_AUTH}")
    # El rol no se borra: puede estar en uso por otra base del mismo servidor.
