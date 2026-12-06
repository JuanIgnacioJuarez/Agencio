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

for _variable in ("DATABASE_URL", "MIGRATIONS_DATABASE_URL"):
    _base = make_url(os.environ[_variable]).database or ""
    # Los tests vacían tablas: nunca deben apuntar a la base de desarrollo o producción.
    assert _base.endswith("_test"), f"{_variable} no apunta a una base de tests: {_base}"

import uuid  # noqa: E402
from collections.abc import Iterator  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from decimal import Decimal  # noqa: E402

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import Engine, create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from alembic import command  # noqa: E402
from app.db.session import SessionLocal, fijar_agencia  # noqa: E402
from app.models import Agencia, Sucursal, Usuario, Vehiculo  # noqa: E402
from app.models.enums import Rol  # noqa: E402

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
        s.commit()
        return DatosAgencia(agencia_id, sucursal.id, usuario.id, vehiculo.id)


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
