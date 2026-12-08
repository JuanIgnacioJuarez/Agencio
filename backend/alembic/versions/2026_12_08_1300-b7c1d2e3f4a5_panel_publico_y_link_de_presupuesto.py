"""panel publico y link de presupuesto

Los visitantes del catálogo y del link de un presupuesto no tienen sesión: no hay
agencia fijada y RLS no deja ver nada. Igual que el login, entran por funciones
SECURITY DEFINER que corren como roles acotados, con dos capas de protección:

1. Permisos por columna: los roles solo pueden leer las columnas públicas. Costo,
   patente, DNI, teléfonos de clientes... no están otorgados, así que ni una función
   con un error podría devolverlos: la base responde "permission denied".
2. Políticas por fila, propias de cada rol:
   - agencio_catalogo ve solo vehículos disponibles de agencias que no estén en solo
     lectura ni canceladas, y las fotos de esos vehículos.
   - agencio_link ve solo el presupuesto cuyo token se pidió (la función lo fija en
     app.token_presupuesto) y lo que ese presupuesto referencia: su vehículo, sus fotos,
     el nombre del cliente y del vendedor, la sucursal y la agencia.

Las funciones devuelven filas crudas; qué se muestra (vencido, no disponible, pausado)
lo decide la API, que es donde se prueba más fácil.

Revision ID: b7c1d2e3f4a5
Revises: e4617e6fcc05
Create Date: 2026-12-08 13:00:00

"""

from collections.abc import Sequence

from alembic import op

revision: str = "b7c1d2e3f4a5"
down_revision: str | Sequence[str] | None = "e4617e6fcc05"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROL_APP = "agencio_app"
ROL_CATALOGO = "agencio_catalogo"
ROL_LINK = "agencio_link"

# Estados de la suscripción en los que el panel público se pausa (docs, sección 3).
ESTADOS_PAUSADOS = "('solo_lectura', 'cancelada')"

COLUMNAS_VEHICULO = (
    "id, agencia_id, sucursal_id, tipo_vehiculo, marca, modelo, version, anio, kilometraje, "
    "combustible, transmision, carroceria, cilindrada, color, color_detalle, precio, "
    "moneda_precio, descripcion, estado, creado_en"
)
COLUMNAS_FOTO = "id, agencia_id, vehiculo_id, ruta, orden, es_portada"
COLUMNAS_SUCURSAL = "id, agencia_id, nombre, direccion, whatsapp"
COLUMNAS_AGENCIA = "id, nombre, slug, whatsapp, logo_ruta, estado_suscripcion"

# Rol -> tabla -> columnas que puede leer.
PERMISOS = {
    ROL_CATALOGO: {
        "agencia": COLUMNAS_AGENCIA,
        "sucursal": COLUMNAS_SUCURSAL,
        "vehiculo": COLUMNAS_VEHICULO,
        "foto_vehiculo": COLUMNAS_FOTO,
    },
    ROL_LINK: {
        "agencia": COLUMNAS_AGENCIA,
        "sucursal": COLUMNAS_SUCURSAL,
        "vehiculo": COLUMNAS_VEHICULO,
        "foto_vehiculo": COLUMNAS_FOTO,
        # Del cliente y del vendedor, solo el nombre (sin apellido, DNI ni contacto).
        "cliente": "id, agencia_id, nombre",
        "usuario": "id, agencia_id, nombre",
        "presupuesto": (
            "id, agencia_id, sucursal_id, vehiculo_id, cliente_id, usuario_id, precio, "
            "moneda, fecha_emision, fecha_vencimiento, estado, observaciones, token_publico"
        ),
    },
}

# Rol -> tabla -> condición de la política propia de ese rol.
POLITICAS = {
    ROL_CATALOGO: {
        # Los datos de contacto de una agencia son públicos: se ven aunque esté pausada,
        # para mostrar el aviso con su WhatsApp.
        "agencia": "true",
        "sucursal": "true",
        "vehiculo": f"""
            estado = 'disponible' AND EXISTS (
                SELECT 1 FROM agencia a
                WHERE a.id = vehiculo.agencia_id
                  AND a.estado_suscripcion NOT IN {ESTADOS_PAUSADOS}
            )""",
        # La subconsulta pasa por la política de vehiculo: solo fotos de los visibles.
        "foto_vehiculo": (
            "EXISTS (SELECT 1 FROM vehiculo v WHERE v.id = foto_vehiculo.vehiculo_id)"
        ),
    },
    ROL_LINK: {
        "presupuesto": "token_publico = current_setting('app.token_presupuesto', true)",
        # Cada subconsulta pasa por la política de presupuesto: solo lo del token pedido.
        "vehiculo": "EXISTS (SELECT 1 FROM presupuesto p WHERE p.vehiculo_id = vehiculo.id)",
        "foto_vehiculo": (
            "EXISTS (SELECT 1 FROM presupuesto p WHERE p.vehiculo_id = foto_vehiculo.vehiculo_id)"
        ),
        "cliente": "EXISTS (SELECT 1 FROM presupuesto p WHERE p.cliente_id = cliente.id)",
        "usuario": "EXISTS (SELECT 1 FROM presupuesto p WHERE p.usuario_id = usuario.id)",
        "sucursal": "EXISTS (SELECT 1 FROM presupuesto p WHERE p.sucursal_id = sucursal.id)",
        "agencia": "EXISTS (SELECT 1 FROM presupuesto p WHERE p.agencia_id = agencia.id)",
    },
}

FUNCIONES = {
    ROL_CATALOGO: [
        "publico_agencia(text)",
        "publico_catalogo(text, tipo_vehiculo, text, moneda, numeric, numeric, integer, "
        "integer, combustible, transmision, carroceria, text, integer, integer)",
        "publico_vehiculo(text, uuid)",
    ],
    ROL_LINK: ["publico_presupuesto(text)"],
}

# Datos públicos de un vehículo, con la sucursal y el WhatsApp de contacto (el de la
# sucursal o, si no tiene, el de la agencia).
_CAMPOS_VEHICULO_SQL = """
    v.id, v.tipo_vehiculo, v.marca, v.modelo, v.version, v.anio, v.kilometraje,
    v.combustible, v.transmision, v.carroceria, v.cilindrada, v.color, v.color_detalle,
    v.precio, v.moneda_precio"""
_COLUMNAS_VEHICULO_RETORNO = """
    id uuid, tipo_vehiculo tipo_vehiculo, marca varchar, modelo varchar, version varchar,
    anio smallint, kilometraje integer, combustible combustible, transmision transmision,
    carroceria carroceria, cilindrada integer, color color, color_detalle varchar,
    precio numeric, moneda_precio moneda"""


def _crear_rol(rol: str) -> None:
    op.execute(f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{rol}') THEN
                CREATE ROLE {rol} NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
            END IF;
        END
        $$;
    """)
    # Quien corre la migración tiene que poder asignarle las funciones al rol.
    op.execute(f"GRANT {rol} TO CURRENT_USER")
    op.execute(f"GRANT USAGE ON SCHEMA public TO {rol}")


def _funciones_del_catalogo() -> None:
    op.execute("""
        CREATE FUNCTION publico_agencia(p_slug text)
        RETURNS TABLE (
            nombre varchar, slug varchar, whatsapp varchar, logo_ruta varchar,
            pausada boolean, marcas text[]
        )
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT a.nombre, a.slug, a.whatsapp, a.logo_ruta,
                   a.estado_suscripcion IN ('solo_lectura', 'cancelada'),
                   -- Para el filtro de marca: solo las que tienen algo publicado.
                   ARRAY(
                       SELECT DISTINCT v.marca::text FROM vehiculo v
                       WHERE v.agencia_id = a.id AND v.estado = 'disponible'
                       ORDER BY 1
                   )
            FROM agencia a
            WHERE a.slug = lower(p_slug)
        $$
    """)

    op.execute(f"""
        CREATE FUNCTION publico_catalogo(
            p_slug text,
            p_tipo tipo_vehiculo,
            p_marca text,
            p_moneda moneda,
            p_precio_min numeric,
            p_precio_max numeric,
            p_anio_min integer,
            p_anio_max integer,
            p_combustible combustible,
            p_transmision transmision,
            p_carroceria carroceria,
            p_orden text,
            p_limite integer,
            p_desde integer
        )
        RETURNS TABLE ({_COLUMNAS_VEHICULO_RETORNO},
            sucursal_nombre varchar, portada varchar, total bigint
        )
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT {_CAMPOS_VEHICULO_SQL},
                   s.nombre,
                   (SELECT f.ruta FROM foto_vehiculo f
                    WHERE f.vehiculo_id = v.id ORDER BY f.es_portada DESC, f.orden LIMIT 1),
                   count(*) OVER ()
            FROM vehiculo v
            JOIN agencia a ON a.id = v.agencia_id
            JOIN sucursal s ON s.id = v.sucursal_id
            WHERE a.slug = lower(p_slug)
              -- La política ya lo exige; se repite para que la consulta lo diga.
              AND v.estado = 'disponible'
              AND (p_tipo IS NULL OR v.tipo_vehiculo = p_tipo)
              AND (p_marca IS NULL OR lower(v.marca) = lower(p_marca))
              AND (p_moneda IS NULL OR v.moneda_precio = p_moneda)
              AND (p_precio_min IS NULL OR v.precio >= p_precio_min)
              AND (p_precio_max IS NULL OR v.precio <= p_precio_max)
              AND (p_anio_min IS NULL OR v.anio >= p_anio_min)
              AND (p_anio_max IS NULL OR v.anio <= p_anio_max)
              AND (p_combustible IS NULL OR v.combustible = p_combustible)
              AND (p_transmision IS NULL OR v.transmision = p_transmision)
              AND (p_carroceria IS NULL OR v.carroceria = p_carroceria)
            ORDER BY
                -- Sin filtro de moneda, ordenar por precio agrupa primero por moneda:
                -- 10.000 pesos no son menos que 9.000 dólares.
                CASE WHEN p_orden IN ('precio_menor', 'precio_mayor')
                     THEN v.moneda_precio END,
                CASE WHEN p_orden = 'precio_menor' THEN v.precio END ASC,
                CASE WHEN p_orden = 'precio_mayor' THEN v.precio END DESC,
                v.creado_en DESC, v.id
            LIMIT least(p_limite, 48) OFFSET p_desde
        $$
    """)

    op.execute(f"""
        CREATE FUNCTION publico_vehiculo(p_slug text, p_vehiculo_id uuid)
        RETURNS TABLE ({_COLUMNAS_VEHICULO_RETORNO},
            descripcion text, sucursal_nombre varchar, sucursal_direccion varchar,
            whatsapp varchar, fotos text[]
        )
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT {_CAMPOS_VEHICULO_SQL},
                   v.descripcion, s.nombre, s.direccion,
                   coalesce(nullif(s.whatsapp, ''), a.whatsapp)::varchar,
                   ARRAY(
                       SELECT f.ruta::text FROM foto_vehiculo f
                       WHERE f.vehiculo_id = v.id
                       ORDER BY f.es_portada DESC, f.orden, f.id
                   )
            FROM vehiculo v
            JOIN agencia a ON a.id = v.agencia_id
            JOIN sucursal s ON s.id = v.sucursal_id
            WHERE a.slug = lower(p_slug) AND v.id = p_vehiculo_id AND v.estado = 'disponible'
        $$
    """)


def _funcion_del_link() -> None:
    # plpgsql porque tiene que fijar el token antes de leer: la política de presupuesto
    # solo deja ver la fila cuyo token coincide. VOLATILE porque cambia una variable de
    # la sesión (set_config); una función STABLE no debería tener efectos.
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
            agencia_pausada boolean, fotos text[]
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
                       s.nombre, s.direccion, coalesce(nullif(s.whatsapp, ''), a.whatsapp)::varchar,
                       a.nombre, a.slug, a.logo_ruta,
                       a.estado_suscripcion IN ('solo_lectura', 'cancelada'),
                       ARRAY(
                           SELECT f.ruta::text FROM foto_vehiculo f
                           WHERE f.vehiculo_id = v.id
                           ORDER BY f.es_portada DESC, f.orden, f.id
                       )
                FROM presupuesto p
                JOIN vehiculo v ON v.id = p.vehiculo_id
                JOIN cliente c ON c.id = p.cliente_id
                JOIN usuario u ON u.id = p.usuario_id
                JOIN sucursal s ON s.id = p.sucursal_id
                JOIN agencia a ON a.id = p.agencia_id
                WHERE p.token_publico = p_token;
            -- El token no queda fijado para el resto de la transacción.
            PERFORM set_config('app.token_presupuesto', '', true);
        END
        $$
    """)


def upgrade() -> None:
    for rol, tablas in PERMISOS.items():
        _crear_rol(rol)
        for tabla, columnas in tablas.items():
            op.execute(f"GRANT SELECT ({columnas}) ON {tabla} TO {rol}")
        for tabla, condicion in POLITICAS[rol].items():
            op.execute(f"CREATE POLICY {rol} ON {tabla} FOR SELECT TO {rol} USING ({condicion})")

    _funciones_del_catalogo()
    _funcion_del_link()

    for rol, firmas in FUNCIONES.items():
        # Para ser dueño de una función, el rol necesita CREATE en el schema en ese momento.
        op.execute(f"GRANT CREATE ON SCHEMA public TO {rol}")
        for firma in firmas:
            op.execute(f"ALTER FUNCTION {firma} OWNER TO {rol}")
            op.execute(f"REVOKE ALL ON FUNCTION {firma} FROM PUBLIC")
            op.execute(f"GRANT EXECUTE ON FUNCTION {firma} TO {ROL_APP}")
        op.execute(f"REVOKE CREATE ON SCHEMA public FROM {rol}")


def downgrade() -> None:
    for firmas in FUNCIONES.values():
        for firma in firmas:
            op.execute(f"DROP FUNCTION IF EXISTS {firma}")
    for rol, tablas in PERMISOS.items():
        for tabla in POLITICAS[rol]:
            op.execute(f"DROP POLICY IF EXISTS {rol} ON {tabla}")
        for tabla, columnas in tablas.items():
            op.execute(f"REVOKE SELECT ({columnas}) ON {tabla} FROM {rol}")
        op.execute(f"REVOKE USAGE ON SCHEMA public FROM {rol}")
    # Los roles no se borran: pueden estar en uso por otra base del mismo servidor.
