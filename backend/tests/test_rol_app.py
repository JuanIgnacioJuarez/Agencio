"""Garantías estructurales: el rol de la app y que ninguna tabla quede sin RLS.

Si en el futuro se agrega una tabla de negocio y alguien se olvida de activarle RLS,
test_toda_tabla_tiene_rls_forzado_y_politica falla.
"""

from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.db.base import Base

ROL_APP = make_url(get_settings().database_url).username

# Tablas sin datos de agencias, exentas de RLS a propósito.
TABLAS_SIN_RLS = {"alembic_version"}


def test_la_app_se_conecta_con_el_rol_sin_privilegios(sesion):
    assert sesion.scalar(text("SELECT current_user")) == ROL_APP


def test_el_rol_de_la_app_no_puede_saltarse_rls(sesion):
    fila = sesion.execute(
        text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
    ).one()
    assert fila.rolsuper is False
    assert fila.rolbypassrls is False


def test_el_rol_de_la_app_no_es_dueno_de_ninguna_tabla(sesion):
    tablas_propias = sesion.scalars(
        text("SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tableowner = :rol"),
        {"rol": ROL_APP},
    ).all()
    assert tablas_propias == []


def test_toda_tabla_tiene_rls_forzado_y_politica(engine_dueno):
    with engine_dueno.connect() as conn:
        filas = conn.execute(
            text("""
                SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
                       count(p.polname) AS politicas
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                LEFT JOIN pg_policy p ON p.polrelid = c.oid
                WHERE n.nspname = 'public' AND c.relkind = 'r'
                GROUP BY c.relname, c.relrowsecurity, c.relforcerowsecurity
            """)
        ).all()

    sin_proteccion = [
        f.relname
        for f in filas
        if f.relname not in TABLAS_SIN_RLS
        and not (f.relrowsecurity and f.relforcerowsecurity and f.politicas > 0)
    ]
    assert sin_proteccion == []


def test_todas_las_tablas_de_los_modelos_existen_en_la_base(engine_dueno):
    with engine_dueno.connect() as conn:
        en_base = set(
            conn.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))
        )
    assert set(Base.metadata.tables) <= en_base


def test_el_rol_de_la_app_no_puede_tocar_la_tabla_de_migraciones(sesion):
    privilegio = sesion.scalar(
        text("SELECT has_table_privilege(current_user, 'alembic_version', 'SELECT')")
    )
    assert privilegio is False
