"""Configuración común de los tests.

Los tests corren contra una base aparte (agencio_test) y se conectan igual que la API:
con el rol agencio_app, sujeto a Row-Level Security. El dueño de las tablas solo se usa
para aplicar las migraciones y para vaciar las tablas entre tests.
"""

import os
from pathlib import Path

from sqlalchemy.engine import make_url

# Tiene que ir antes de importar la app: la configuración y el engine se crean al importar.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://agencio_app:agencio_local@localhost:5432/agencio_test",
)
os.environ["MIGRATIONS_DATABASE_URL"] = os.environ.get(
    "TEST_MIGRATIONS_DATABASE_URL", "postgresql+psycopg://localhost:5432/agencio_test"
)

# Las fotos de los tests nunca van al bucket real, aunque el .env de desarrollo use R2.
os.environ["ALMACEN"] = "local"

for _variable in ("DATABASE_URL", "MIGRATIONS_DATABASE_URL"):
    _base = make_url(os.environ[_variable]).database or ""
    # Los tests vacían tablas: nunca deben apuntar a la base de desarrollo o producción.
    assert _base.endswith("_test"), f"{_variable} no apunta a una base de tests: {_base}"

import uuid  # noqa: E402
from collections.abc import Iterator  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from datetime import date  # noqa: E402
from decimal import Decimal  # noqa: E402

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import Engine, create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from alembic import command  # noqa: E402
from app.db.session import SessionLocal, fijar_agencia  # noqa: E402
from app.models import (  # noqa: E402
    Agencia,
    CambioConsignacion,
    CambioPrecio,
    Cliente,
    Consignacion,
    Conversacion,
    FilaImportacion,
    FotoVehiculo,
    Importacion,
    MovimientoVehiculo,
    Notificacion,
    PagoPresupuesto,
    PagoVenta,
    Presupuesto,
    Sena,
    Sucursal,
    TextoAgencia,
    Usuario,
    Vehiculo,
    Venta,
)
from app.models.enums import Rol, TipoNotificacion  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def engine_dueno() -> Iterator[Engine]:
    """Conexión como dueño de las tablas. Solo para preparar y limpiar la base."""
    engine = create_engine(os.environ["MIGRATIONS_DATABASE_URL"])
    yield engine
    engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def base_migrada(engine_dueno: Engine) -> None:
    """Deja la base de tests en la última migración antes de correr los tests."""
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    command.upgrade(config, "head")


@pytest.fixture(autouse=True)
def base_vacia(engine_dueno: Engine) -> Iterator[None]:
    """Cada test arranca y termina con las tablas vacías.

    TRUNCATE no pasa por las políticas RLS, por eso se hace como dueño.
    """
    _vaciar(engine_dueno)
    yield
    _vaciar(engine_dueno)


def _vaciar(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE agencia RESTART IDENTITY CASCADE"))


@pytest.fixture
def sesion() -> Iterator[Session]:
    """Sesión de la app (rol agencio_app), sin agencia fijada."""
    with SessionLocal() as session:
        yield session


@dataclass(frozen=True)
class DatosAgencia:
    agencia_id: uuid.UUID
    sucursal_id: uuid.UUID
    usuario_id: uuid.UUID
    vehiculo_id: uuid.UUID
    cliente_id: uuid.UUID


def crear_agencia(nombre: str) -> DatosAgencia:
    """Crea una agencia completa como lo haría la API: fijando la agencia antes de insertar."""
    agencia_id = uuid.uuid4()
    slug = nombre.lower().replace(" ", "-")
    with SessionLocal() as s:
        fijar_agencia(s, agencia_id)
        s.add(Agencia(id=agencia_id, nombre=nombre, slug=slug, email=f"{slug}@ejemplo.com"))
        s.flush()
        sucursal = Sucursal(agencia_id=agencia_id, nombre="Centro", direccion="San Martín 1234")
        s.add(sucursal)
        s.flush()
        usuario = Usuario(
            agencia_id=agencia_id,
            nombre=f"Dueño {nombre}",
            email=f"dueno@{slug}.com",
            password_hash="x",
            rol=Rol.DUENO,
        )
        vehiculo = Vehiculo(**datos_vehiculo(agencia_id, sucursal.id))
        s.add_all([usuario, vehiculo])
        s.flush()
        cliente = Cliente(**datos_cliente(agencia_id, usuario.id))
        s.add_all([datos_foto(agencia_id, vehiculo.id), cliente])
        s.add(Conversacion(agencia_id=agencia_id, usuario_id=usuario.id, mensajes=[]))
        s.add(
            TextoAgencia(
                agencia_id=agencia_id, titulo="Horarios", contenido="Lunes a viernes de 9 a 18"
            )
        )
        s.flush()
        # Una seña ya devuelta: existe la fila, pero el vehículo sigue disponible.
        sena = Sena(
            agencia_id=agencia_id,
            vehiculo_id=vehiculo.id,
            cliente_id=cliente.id,
            usuario_id=usuario.id,
            monto=Decimal("500"),
            moneda="USD",
            fecha=date(2026, 12, 1),
            vencimiento_dias=7,
            estado="devuelta",
        )
        presupuesto = Presupuesto(
            **datos_presupuesto(agencia_id, sucursal.id, vehiculo.id, cliente.id, usuario.id)
        )
        s.add_all([sena, presupuesto])
        s.flush()
        s.add(
            PagoPresupuesto(
                agencia_id=agencia_id,
                presupuesto_id=presupuesto.id,
                orden=0,
                tipo="contado",
                monto=Decimal("18500"),
                moneda="USD",
            )
        )
        # Una venta anulada: existe la fila, pero el vehículo volvió a estar disponible.
        venta = Venta(
            agencia_id=agencia_id,
            sucursal_id=sucursal.id,
            vehiculo_id=vehiculo.id,
            cliente_id=cliente.id,
            usuario_id=usuario.id,
            precio_final=Decimal("18500"),
            moneda="USD",
            fecha=date(2026, 12, 2),
            estado="anulada",
        )
        s.add(venta)
        s.flush()
        s.add(
            PagoVenta(
                agencia_id=agencia_id,
                venta_id=venta.id,
                orden=0,
                tipo="contado",
                monto=Decimal("18500"),
                moneda="USD",
            )
        )
        # Un consignado ya retirado, con un cambio de acuerdo: no aparece en el stock.
        consignado = Vehiculo(
            **{
                **datos_vehiculo(agencia_id, sucursal.id),
                "origen": "consignacion",
                "marca": "Fiat",
                "modelo": "Uno",
                "costo": None,
                "moneda_costo": None,
                "estado": "retirado",
            }
        )
        s.add(consignado)
        s.flush()
        consignacion = Consignacion(
            agencia_id=agencia_id,
            vehiculo_id=consignado.id,
            consignante_id=cliente.id,
            tipo_acuerdo="porcentaje",
            valor_acuerdo=Decimal("10"),
            fecha_inicio=date(2026, 11, 1),
            estado="retirada",
        )
        s.add(consignacion)
        s.flush()
        s.add(
            CambioConsignacion(
                agencia_id=agencia_id,
                consignacion_id=consignacion.id,
                usuario_id=usuario.id,
                tipo_acuerdo_anterior="porcentaje",
                valor_anterior=Decimal("8"),
                tipo_acuerdo_nuevo="porcentaje",
                valor_nuevo=Decimal("10"),
                fecha=date(2026, 11, 15),
            )
        )
        importacion = Importacion(
            agencia_id=agencia_id,
            usuario_id=usuario.id,
            sucursal_id=sucursal.id,
            archivo="stock.xlsx",
            columnas=[],
            avisos=[],
        )
        s.add(importacion)
        s.flush()
        s.add(
            FilaImportacion(
                agencia_id=agencia_id, importacion_id=importacion.id, numero=2, original=[]
            )
        )
        # Historial y avisos: un traslado necesita una segunda sucursal.
        norte = Sucursal(agencia_id=agencia_id, nombre="Norte", direccion="Las Heras 500")
        s.add(norte)
        s.flush()
        s.add_all(
            [
                MovimientoVehiculo(
                    agencia_id=agencia_id,
                    vehiculo_id=vehiculo.id,
                    sucursal_origen_id=norte.id,
                    sucursal_destino_id=sucursal.id,
                    usuario_id=usuario.id,
                ),
                CambioPrecio(
                    agencia_id=agencia_id,
                    vehiculo_id=vehiculo.id,
                    usuario_id=usuario.id,
                    precio_anterior=Decimal("19000"),
                    moneda_anterior="USD",
                    precio_nuevo=Decimal("18500"),
                    moneda_nueva="USD",
                ),
                Notificacion(
                    agencia_id=agencia_id,
                    usuario_id=usuario.id,
                    tipo=TipoNotificacion.CAMBIO_PRECIO,
                    vehiculo_id=vehiculo.id,
                    mensaje="Cambio de precio",
                ),
            ]
        )
        s.flush()
        s.commit()
        return DatosAgencia(agencia_id, sucursal.id, usuario.id, vehiculo.id, cliente.id)


def datos_foto(agencia_id: uuid.UUID, vehiculo_id: uuid.UUID) -> FotoVehiculo:
    return FotoVehiculo(
        agencia_id=agencia_id,
        vehiculo_id=vehiculo_id,
        ruta=f"agencias/{agencia_id}/vehiculos/{vehiculo_id}/{uuid.uuid4()}.webp",
        orden=0,
        es_portada=True,
        ancho=1600,
        alto=1200,
        tamano_bytes=150_000,
    )


def datos_cliente(agencia_id: uuid.UUID, usuario_id: uuid.UUID) -> dict:
    return {
        "agencia_id": agencia_id,
        "usuario_id": usuario_id,
        "nombre": "Ana",
        "apellido": "Pérez",
        "dni": "30123456",
    }


def datos_presupuesto(
    agencia_id: uuid.UUID,
    sucursal_id: uuid.UUID,
    vehiculo_id: uuid.UUID,
    cliente_id: uuid.UUID,
    usuario_id: uuid.UUID,
) -> dict:
    return {
        "agencia_id": agencia_id,
        "sucursal_id": sucursal_id,
        "vehiculo_id": vehiculo_id,
        "cliente_id": cliente_id,
        "usuario_id": usuario_id,
        "precio": Decimal("18500"),
        "moneda": "USD",
        "validez_dias": 7,
        "fecha_emision": date(2026, 12, 7),
        "token_publico": uuid.uuid4().hex,
    }


def datos_vehiculo(agencia_id: uuid.UUID, sucursal_id: uuid.UUID) -> dict:
    return {
        "agencia_id": agencia_id,
        "sucursal_id": sucursal_id,
        "origen": "compra",
        "tipo_vehiculo": "auto",
        "marca": "Toyota",
        "modelo": "Corolla",
        "version": "XEI 1.8",
        "anio": 2019,
        "kilometraje": 80000,
        "combustible": "nafta",
        "transmision": "automatica",
        "carroceria": "sedan",
        "color": "gris",
        "precio": Decimal("18500"),
        "moneda_precio": "USD",
    }


@pytest.fixture
def agencia_a() -> DatosAgencia:
    return crear_agencia("Autos Maipu")


@pytest.fixture
def agencia_b() -> DatosAgencia:
    return crear_agencia("Motos Lujan")


# --- API ---------------------------------------------------------------------


@dataclass
class Cuenta:
    """Una agencia dada de alta por la API, con su dueño logueado."""

    slug: str
    headers: dict[str, str]
    sucursal_id: str


@pytest.fixture
def cliente():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def alta_agencia(cliente, slug: str) -> Cuenta:
    respuesta = cliente.post(
        "/auth/registro",
        json={
            "agencia_nombre": f"Agencia {slug}",
            "slug": slug,
            "agencia_email": f"contacto@{slug}.com",
            "sucursal_nombre": "Centro",
            "sucursal_direccion": "San Martín 1234",
            "dueno_nombre": "Dueño",
            "dueno_email": f"dueno@{slug}.com",
            "dueno_password": "clave-del-dueno",
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    headers = {"Authorization": f"Bearer {respuesta.json()['access_token']}"}
    sucursal_id = cliente.get("/sucursales", headers=headers).json()[0]["id"]
    return Cuenta(slug=slug, headers=headers, sucursal_id=sucursal_id)


def login(cliente, email: str, password: str) -> dict[str, str]:
    respuesta = cliente.post("/auth/login", json={"email": email, "password": password})
    assert respuesta.status_code == 200, respuesta.text
    return {"Authorization": f"Bearer {respuesta.json()['access_token']}"}


@pytest.fixture
def cuenta_a(cliente) -> Cuenta:
    return alta_agencia(cliente, "autos-maipu")


@pytest.fixture
def cuenta_b(cliente) -> Cuenta:
    return alta_agencia(cliente, "motos-lujan")


@pytest.fixture
def vendedor_a(cliente, cuenta_a: Cuenta) -> dict[str, str]:
    """Headers de un vendedor de la agencia A que ya cambió su contraseña inicial."""
    respuesta = cliente.post(
        "/usuarios",
        headers=cuenta_a.headers,
        json={
            "nombre": "Vendedor",
            "email": "vendedor@autos-maipu.com",
            "sucursal_id": cuenta_a.sucursal_id,
            "password_inicial": "clave-inicial",
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    headers = login(cliente, "vendedor@autos-maipu.com", "clave-inicial")
    cambio = cliente.post(
        "/auth/cambiar-password",
        headers=headers,
        json={"password_actual": "clave-inicial", "password_nueva": "clave-propia"},
    )
    assert cambio.status_code == 204, cambio.text
    return headers


def json_vehiculo(sucursal_id: str, **cambios) -> dict:
    datos = {
        "sucursal_id": sucursal_id,
        "origen": "compra",
        "tipo_vehiculo": "auto",
        "marca": "Toyota",
        "modelo": "Corolla",
        "version": "XEI 1.8",
        "anio": 2019,
        "kilometraje": 80000,
        "combustible": "nafta",
        "transmision": "automatica",
        "carroceria": "sedan",
        "color": "gris",
        "precio": "18500",
        "moneda_precio": "USD",
    }
    datos.update(cambios)
    return datos
