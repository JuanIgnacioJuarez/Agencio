"""Conexión a PostgreSQL y sesión por request."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Dependencia de FastAPI: abre una sesión por request y la cierra al terminar.

    En el paso 2 acá se fija la agencia de la sesión para Row-Level Security.
    """
    with SessionLocal() as session:
        yield session
