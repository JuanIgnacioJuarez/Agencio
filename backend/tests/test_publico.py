"""Panel público y link del presupuesto.

Lo más importante de este archivo: que nada privado salga sin sesión. Se prueba en dos
niveles: la API (lo que ve un comprador) y la base (que los roles públicos no puedan
leer columnas privadas ni filas ajenas aunque una función tuviera un error).
"""

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import Engine, text, update
from sqlalchemy.exc import ProgrammingError

from app.db.session import SessionLocal, fijar_agencia
from app.models import Agencia, Presupuesto, Sucursal, Vehiculo
from tests.conftest import Cuenta, datos_foto, json_vehiculo

PATENTE = "AB123CD"
COSTO = "14321"

CAMPOS_PUBLICOS_VEHICULO = {
    "id",
    "tipo_vehiculo",
    "marca",
    "modelo",
    "version",
    "anio",
    "kilometraje",
    "combustible",
    "transmision",
    "carroceria",
    "cilindrada",
    "color",
    "color_detalle",
    "precio",
    "moneda_precio",
}


# --- Ayudas ----------------------------------------------------------------------------


def agencia_id(cliente, cuenta: Cuenta) -> uuid.UUID:
    return uuid.UUID(cliente.get("/auth/yo", headers=cuenta.headers).json()["agencia_id"])


def en_la_agencia(id_agencia: uuid.UUID, *sentencias) -> None:
    """Cambia datos como lo haría la app (con RLS), para lo que todavía no tiene endpoint."""
    with SessionLocal() as s:
        fijar_agencia(s, id_agencia)
        for sentencia in sentencias:
            s.execute(sentencia)
        s.commit()


def alta_vehiculo(cliente, cuenta: Cuenta, estado: str | None = None, **cambios) -> dict:
    datos = json_vehiculo(cuenta.sucursal_id, patente=PATENTE, costo=COSTO, moneda_costo="USD")
    datos.update(cambios)
    respuesta = cliente.post("/vehiculos", headers=cuenta.headers, json=datos)
    assert respuesta.status_code == 201, respuesta.text
    if estado is None:
        return respuesta.json()
    # El alta siempre deja el vehículo disponible; el estado se cambia editándolo.
    edicion = cliente.patch(
        f"/vehiculos/{respuesta.json()['id']}", headers=cuenta.headers, json={"estado": estado}
    )
    assert edicion.status_code == 200, edicion.text
    return edicion.json()


def alta_presupuesto(cliente, cuenta: Cuenta, vehiculo_id: str, **datos) -> dict:
    ana = cliente.post(
        "/clientes",
        headers=cuenta.headers,
        json={"nombre": "Ana", "apellido": "Pérez", "dni": "30123456", "telefono": "2615551234"},
    )
    assert ana.status_code == 201, ana.text
    respuesta = cliente.post(
        "/presupuestos",
        headers=cuenta.headers,
        json={"vehiculo_id": vehiculo_id, "cliente_id": ana.json()["id"], **datos},
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def ids(respuesta) -> set[str]:
    assert respuesta.status_code == 200, respuesta.text
    return {v["id"] for v in respuesta.json()["vehiculos"]}


@pytest.fixture
def auto(cliente, cuenta_a) -> dict:
    return alta_vehiculo(cliente, cuenta_a)


# --- Catálogo --------------------------------------------------------------------------


def test_el_catalogo_no_necesita_sesion(cliente, cuenta_a, auto):
    assert ids(cliente.get("/publico/agencias/autos-maipu/vehiculos")) == {auto["id"]}


def test_el_catalogo_solo_muestra_vehiculos_disponibles(cliente, cuenta_a, auto):
    en_preparacion = alta_vehiculo(cliente, cuenta_a, estado="en_preparacion")
    archivado = alta_vehiculo(cliente, cuenta_a)
    cliente.delete(f"/vehiculos/{archivado['id']}", headers=cuenta_a.headers)
    vendido = alta_vehiculo(cliente, cuenta_a)
    en_la_agencia(
        agencia_id(cliente, cuenta_a),
        update(Vehiculo).where(Vehiculo.id == vendido["id"]).values(estado="vendido"),
    )

    assert ids(cliente.get("/publico/agencias/autos-maipu/vehiculos")) == {auto["id"]}
    for oculto in (en_preparacion, archivado, vendido):
        respuesta = cliente.get(f"/publico/agencias/autos-maipu/vehiculos/{oculto['id']}")
        assert respuesta.status_code == 404


def test_el_catalogo_no_filtra_ningun_campo_privado(cliente, cuenta_a, auto):
    respuesta = cliente.get("/publico/agencias/autos-maipu/vehiculos")
    vehiculo = respuesta.json()["vehiculos"][0]
    assert set(vehiculo) == CAMPOS_PUBLICOS_VEHICULO | {"sucursal_nombre", "portada_url"}
    assert PATENTE not in respuesta.text and COSTO not in respuesta.text


def test_el_detalle_no_filtra_ningun_campo_privado(cliente, cuenta_a, auto):
    respuesta = cliente.get(f"/publico/agencias/autos-maipu/vehiculos/{auto['id']}")
    assert respuesta.status_code == 200
    extras = {"descripcion", "sucursal_nombre", "sucursal_direccion", "whatsapp", "fotos"}
    assert set(respuesta.json()) == CAMPOS_PUBLICOS_VEHICULO | extras
    assert PATENTE not in respuesta.text and COSTO not in respuesta.text


def test_no_se_ve_el_stock_de_otra_agencia(cliente, cuenta_a, cuenta_b, auto):
    de_b = alta_vehiculo(cliente, cuenta_b)
    assert ids(cliente.get("/publico/agencias/autos-maipu/vehiculos")) == {auto["id"]}
    assert ids(cliente.get("/publico/agencias/motos-lujan/vehiculos")) == {de_b["id"]}
    # El id existe, pero en otra agencia: igual que si no existiera.
    respuesta = cliente.get(f"/publico/agencias/autos-maipu/vehiculos/{de_b['id']}")
    assert respuesta.status_code == 404


def test_una_agencia_inexistente_da_404(cliente):
    assert cliente.get("/publico/agencias/no-existe").status_code == 404
    assert cliente.get("/publico/agencias/no-existe/vehiculos").status_code == 404


def test_datos_de_la_agencia(cliente, cuenta_a, auto):
    alta_vehiculo(cliente, cuenta_a, marca="Ford", modelo="Ranger", carroceria="camioneta")
    oculto = alta_vehiculo(cliente, cuenta_a, marca="Fiat", estado="en_preparacion")
    assert oculto["estado"] == "en_preparacion"

    agencia = cliente.get("/publico/agencias/autos-maipu").json()
    assert agencia == {
        "nombre": "Agencia autos-maipu",
        "slug": "autos-maipu",
        "whatsapp": None,
        "logo_url": None,
        "pausada": False,
        # Fiat no tiene nada publicado: no aparece en el filtro.
        "marcas": ["Ford", "Toyota"],
    }


def test_filtros_combinables(cliente, cuenta_a, auto):
    ranger = alta_vehiculo(
        cliente,
        cuenta_a,
        marca="Ford",
        modelo="Ranger",
        carroceria="camioneta",
        combustible="diesel",
        transmision="manual",
        anio=2021,
        precio="32000",
    )
    moto = alta_vehiculo(
        cliente,
        cuenta_a,
        tipo_vehiculo="moto",
        marca="Honda",
        modelo="CB 250",
        carroceria="calle",
        cilindrada=250,
        transmision="manual",
        anio=2022,
        precio="6900000",
        moneda_precio="ARS",
    )
    base = "/publico/agencias/autos-maipu/vehiculos"

    assert ids(cliente.get(base)) == {auto["id"], ranger["id"], moto["id"]}
    assert ids(cliente.get(base, params={"tipo_vehiculo": "moto"})) == {moto["id"]}
    assert ids(cliente.get(base, params={"marca": "ford"})) == {ranger["id"]}
    assert ids(cliente.get(base, params={"combustible": "diesel"})) == {ranger["id"]}
    assert ids(cliente.get(base, params={"transmision": "automatica"})) == {auto["id"]}
    assert ids(cliente.get(base, params={"carroceria": "sedan"})) == {auto["id"]}
    assert ids(cliente.get(base, params={"anio_min": 2020, "anio_max": 2021})) == {ranger["id"]}
    # El rango de precio compara solo dentro de la moneda elegida.
    en_usd = {"moneda": "USD", "precio_min": "20000", "precio_max": "40000"}
    assert ids(cliente.get(base, params=en_usd)) == {ranger["id"]}
    assert ids(cliente.get(base, params={"moneda": "ARS"})) == {moto["id"]}
    combinados = {"tipo_vehiculo": "auto", "moneda": "USD", "precio_max": "20000"}
    assert ids(cliente.get(base, params=combinados)) == {auto["id"]}


@pytest.mark.parametrize(
    "params",
    [
        {"precio_min": "1000"},  # sin moneda
        {"moneda": "USD", "precio_min": "5000", "precio_max": "1000"},
        {"anio_min": 2022, "anio_max": 2020},
        {"limite": 500},
        {"orden": "costo"},
    ],
)
def test_filtros_invalidos(cliente, cuenta_a, params):
    respuesta = cliente.get("/publico/agencias/autos-maipu/vehiculos", params=params)
    assert respuesta.status_code == 422


def test_orden_y_paginado(cliente, cuenta_a, auto):
    caro = alta_vehiculo(cliente, cuenta_a, precio="30000")
    barato = alta_vehiculo(cliente, cuenta_a, precio="9000")
    base = "/publico/agencias/autos-maipu/vehiculos"

    def orden(**params):
        return [v["id"] for v in cliente.get(base, params=params).json()["vehiculos"]]

    assert orden() == [barato["id"], caro["id"], auto["id"]]  # recientes primero
    assert orden(orden="precio_menor") == [barato["id"], auto["id"], caro["id"]]
    assert orden(orden="precio_mayor") == [caro["id"], auto["id"], barato["id"]]

    pagina = cliente.get(base, params={"orden": "precio_menor", "limite": 2, "desde": 2}).json()
    assert pagina["total"] == 3
    assert [v["id"] for v in pagina["vehiculos"]] == [caro["id"]]


def test_fotos_y_whatsapp(cliente, cuenta_a, auto):
    id_agencia = agencia_id(cliente, cuenta_a)
    vehiculo_id = uuid.UUID(auto["id"])
    portada = datos_foto(id_agencia, vehiculo_id)
    segunda = datos_foto(id_agencia, vehiculo_id)
    segunda.es_portada, segunda.orden = False, 1
    with SessionLocal() as s:
        fijar_agencia(s, id_agencia)
        s.add_all([segunda, portada])
        s.execute(update(Agencia).values(whatsapp="5492614000000"))
        s.commit()

    url = f"/publico/agencias/autos-maipu/vehiculos/{auto['id']}"
    detalle = cliente.get(url).json()
    assert [f.rsplit("/", 1)[1] for f in detalle["fotos"]] == [
        portada.ruta.rsplit("/", 1)[1],
        segunda.ruta.rsplit("/", 1)[1],
    ]
    # Sin WhatsApp propio de la sucursal, el de la agencia.
    assert detalle["whatsapp"] == "5492614000000"
    en_lista = cliente.get("/publico/agencias/autos-maipu/vehiculos").json()["vehiculos"][0]
    assert en_lista["portada_url"] == detalle["fotos"][0]

    en_la_agencia(id_agencia, update(Sucursal).values(whatsapp="5492615000000"))
    assert cliente.get(url).json()["whatsapp"] == "5492615000000"


@pytest.mark.parametrize("estado", ["solo_lectura", "cancelada"])
def test_una_agencia_pausada_no_muestra_nada(cliente, cuenta_a, auto, estado):
    en_la_agencia(agencia_id(cliente, cuenta_a), update(Agencia).values(estado_suscripcion=estado))

    agencia = cliente.get("/publico/agencias/autos-maipu").json()
    assert agencia["pausada"] is True
    assert agencia["marcas"] == []
    assert ids(cliente.get("/publico/agencias/autos-maipu/vehiculos")) == set()
    assert cliente.get(f"/publico/agencias/autos-maipu/vehiculos/{auto['id']}").status_code == 404


def test_una_agencia_en_gracia_sigue_publicada(cliente, cuenta_a, auto):
    en_la_agencia(
        agencia_id(cliente, cuenta_a), update(Agencia).values(estado_suscripcion="en_gracia")
    )
    assert ids(cliente.get("/publico/agencias/autos-maipu/vehiculos")) == {auto["id"]}


# --- Link del presupuesto --------------------------------------------------------------


def test_el_link_muestra_el_presupuesto(cliente, cuenta_a, auto):
    p = alta_presupuesto(cliente, cuenta_a, auto["id"], precio="17900", moneda="USD")
    respuesta = cliente.get(f"/publico/presupuestos/{p['token_publico']}")
    assert respuesta.status_code == 200

    datos = respuesta.json()
    assert datos["estado"] == "vigente"
    assert datos["agencia"]["slug"] == "autos-maipu"
    presupuesto = datos["presupuesto"]
    assert Decimal(presupuesto["precio"]) == Decimal("17900")
    assert presupuesto["fecha_vencimiento"] == p["fecha_vencimiento"]
    assert presupuesto["cliente_nombre"] == "Ana"
    assert presupuesto["vehiculo"]["id"] == auto["id"]
    assert set(presupuesto["vehiculo"]) == CAMPOS_PUBLICOS_VEHICULO


def test_el_link_no_filtra_datos_privados(cliente, cuenta_a, auto):
    p = alta_presupuesto(cliente, cuenta_a, auto["id"])
    texto = cliente.get(f"/publico/presupuestos/{p['token_publico']}").text
    for privado in (PATENTE, COSTO, "Pérez", "30123456", "2615551234", p["id"], p["cliente_id"]):
        assert privado not in texto


def test_un_presupuesto_en_preparacion_se_ve_en_el_link(cliente, cuenta_a):
    """El catálogo no lo muestra, pero el presupuesto sí: el cliente ya lo está negociando."""
    auto = alta_vehiculo(cliente, cuenta_a, estado="en_preparacion")
    p = alta_presupuesto(cliente, cuenta_a, auto["id"])
    datos = cliente.get(f"/publico/presupuestos/{p['token_publico']}").json()
    assert datos["estado"] == "vigente"
    assert datos["presupuesto"]["vehiculo"]["id"] == auto["id"]


@pytest.mark.parametrize("token", ["inventado-pero-con-formato-valido", "corto", "a" * 200, "x;--"])
def test_un_token_inventado_da_404(cliente, cuenta_a, auto, token):
    alta_presupuesto(cliente, cuenta_a, auto["id"])
    assert cliente.get(f"/publico/presupuestos/{token}").status_code == 404


def test_link_vencido(cliente, cuenta_a, auto, monkeypatch):
    p = alta_presupuesto(cliente, cuenta_a, auto["id"], validez_dias=3)
    vencimiento = date.fromisoformat(p["fecha_vencimiento"])
    url = f"/publico/presupuestos/{p['token_publico']}"

    monkeypatch.setattr("app.api.publico.hoy", lambda: vencimiento)
    assert cliente.get(url).json()["estado"] == "vigente"

    monkeypatch.setattr("app.api.publico.hoy", lambda: vencimiento + timedelta(days=1))
    datos = cliente.get(url).json()
    assert datos["estado"] == "vencido"
    assert datos["presupuesto"] is None
    assert datos["agencia"]["nombre"] == "Agencia autos-maipu"  # para el botón de WhatsApp


@pytest.mark.parametrize(
    ("presupuesto", "vehiculo", "esperado"),
    [
        ("rechazado", "disponible", "no_disponible"),
        ("vigente", "vendido", "no_disponible"),
        ("vigente", "retirado", "no_disponible"),
        ("aceptado", "vendido", "aceptado"),
    ],
)
def test_link_segun_el_estado(cliente, cuenta_a, auto, presupuesto, vehiculo, esperado):
    p = alta_presupuesto(cliente, cuenta_a, auto["id"])
    en_la_agencia(
        agencia_id(cliente, cuenta_a),
        update(Presupuesto).where(Presupuesto.id == p["id"]).values(estado=presupuesto),
        update(Vehiculo).where(Vehiculo.id == auto["id"]).values(estado=vehiculo),
    )
    datos = cliente.get(f"/publico/presupuestos/{p['token_publico']}").json()
    assert datos["estado"] == esperado
    assert (datos["presupuesto"] is not None) == (esperado == "aceptado")


def test_link_con_la_agencia_pausada(cliente, cuenta_a, auto):
    p = alta_presupuesto(cliente, cuenta_a, auto["id"])
    en_la_agencia(
        agencia_id(cliente, cuenta_a), update(Agencia).values(estado_suscripcion="solo_lectura")
    )
    datos = cliente.get(f"/publico/presupuestos/{p['token_publico']}").json()
    assert datos["estado"] == "pausado"
    assert datos["presupuesto"] is None


def test_el_token_no_queda_fijado_en_la_transaccion(sesion, cliente, cuenta_a, auto):
    p = alta_presupuesto(cliente, cuenta_a, auto["id"])
    sesion.execute(text("SELECT * FROM publico_presupuesto(:t)"), {"t": p["token_publico"]})
    assert sesion.scalar(text("SELECT current_setting('app.token_presupuesto', true)")) == ""


# --- Garantías de la base --------------------------------------------------------------


def test_la_app_no_ve_nada_sin_agencia_aunque_existan_las_funciones(sesion, cuenta_a, auto):
    """Las funciones públicas no abren la puerta al resto: sin agencia fijada, nada."""
    assert sesion.scalar(text("SELECT count(*) FROM vehiculo")) == 0
    assert sesion.scalar(text("SELECT count(*) FROM presupuesto")) == 0


@pytest.mark.parametrize("rol", ["agencio_catalogo", "agencio_link"])
def test_la_app_no_puede_hacerse_pasar_por_un_rol_publico(sesion, rol):
    with pytest.raises(ProgrammingError, match="permission denied"):
        sesion.execute(text(f"SET ROLE {rol}"))


@pytest.mark.parametrize("rol", ["agencio_catalogo", "agencio_link"])
@pytest.mark.parametrize(
    ("tabla", "columna"),
    [
        ("vehiculo", "costo"),
        ("vehiculo", "patente"),
        ("vehiculo", "origen"),
        ("cliente", "apellido"),
        ("cliente", "dni"),
        ("cliente", "telefono"),
        ("usuario", "email"),
        ("usuario", "password_hash"),
        ("agencia", "email"),
    ],
)
def test_los_roles_publicos_no_pueden_leer_columnas_privadas(
    engine_dueno: Engine, cuenta_a, rol, tabla, columna
):
    with engine_dueno.connect() as conn:
        conn.execute(text(f"SET ROLE {rol}"))
        with pytest.raises(ProgrammingError, match="permission denied"):
            conn.execute(text(f"SELECT {columna} FROM {tabla}"))


def test_el_rol_del_catalogo_solo_ve_vehiculos_disponibles(engine_dueno, cliente, cuenta_a, auto):
    alta_vehiculo(cliente, cuenta_a, estado="en_preparacion")
    with engine_dueno.connect() as conn:
        conn.execute(text("SET ROLE agencio_catalogo"))
        assert conn.scalars(text("SELECT id::text FROM vehiculo")).all() == [auto["id"]]
        # Los presupuestos no son del catálogo: ni siquiera tiene permiso sobre la tabla.
        with pytest.raises(ProgrammingError, match="permission denied"):
            conn.execute(text("SELECT count(*) FROM presupuesto"))


def test_el_rol_del_link_solo_ve_el_presupuesto_del_token(
    engine_dueno, cliente, cuenta_a, cuenta_b, auto
):
    p_a = alta_presupuesto(cliente, cuenta_a, auto["id"])
    otro = alta_vehiculo(cliente, cuenta_b)
    alta_presupuesto(cliente, cuenta_b, otro["id"])

    with engine_dueno.connect() as conn:
        conn.execute(text("SET ROLE agencio_link"))
        # Sin token no ve nada, ni siquiera lo que alcanzaría un presupuesto.
        for tabla in ("presupuesto", "vehiculo", "cliente", "usuario", "sucursal", "agencia"):
            assert conn.scalar(text(f"SELECT count(id) FROM {tabla}")) == 0, tabla

        conn.execute(
            text("SELECT set_config('app.token_presupuesto', :t, false)"),
            {"t": p_a["token_publico"]},
        )
        assert conn.scalars(text("SELECT id::text FROM presupuesto")).all() == [p_a["id"]]
        assert conn.scalars(text("SELECT id::text FROM vehiculo")).all() == [auto["id"]]
        for tabla in ("cliente", "usuario", "sucursal", "agencia"):
            assert conn.scalar(text(f"SELECT count(id) FROM {tabla}")) == 1, tabla


# --- Alta de agencia -------------------------------------------------------------------


@pytest.mark.parametrize("slug", ["login", "panel", "p", "api"])
def test_un_slug_reservado_se_rechaza(cliente, slug):
    respuesta = cliente.post(
        "/auth/registro",
        json={
            "agencia_nombre": "Agencia",
            "slug": slug,
            "agencia_email": "contacto@agencia.com",
            "sucursal_nombre": "Centro",
            "sucursal_direccion": "San Martín 1234",
            "dueno_nombre": "Dueño",
            "dueno_email": "dueno@agencia.com",
            "dueno_password": "clave-del-dueno",
        },
    )
    assert respuesta.status_code == 422
