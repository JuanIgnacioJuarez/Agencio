"""Conexión a PostgreSQL, sesión por request y agencia de la sesión para Row-Level Security."""

import uuid
from collections.abc import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

_CLAVE_AGENCIA = "agencia_id"


def fijar_agencia(session: Session, agencia_id: uuid.UUID) -> None:
    """Define la agencia de la sesión. Las políticas RLS solo dejan ver sus filas.

    Si ya hay una transacción abierta se aplica en el momento; y cada transacción
    nueva lo vuelve a aplicar (ver _aplicar_agencia_al_empezar).
    """
    session.info[_CLAVE_AGENCIA] = agencia_id
    if session.in_transaction():
        _set_config(session.connection(), agencia_id)


@event.listens_for(Session, "after_begin")
def _aplicar_agencia_al_empezar(session: Session, transaction, connection) -> None:
    agencia_id = session.info.get(_CLAVE_AGENCIA)
    if agencia_id is not None:
        _set_config(connection, agencia_id)


def _set_config(connection, agencia_id: uuid.UUID) -> None:
    # El tercer argumento (true) hace que el valor dure solo hasta el fin de la
    # transacción: una conexión que vuelve al pool no arrastra la agencia anterior.
    connection.execute(
        text("SELECT set_config('app.agencia_id', :agencia_id, true)"),
        {"agencia_id": str(agencia_id)},
    )


def get_db() -> Iterator[Session]:
    """Dependencia de FastAPI: abre una sesión por request y la cierra al terminar.

    La agencia la fija después la dependencia de autenticación (paso 4), a partir
    del usuario logueado; nunca viene del cliente ni del modelo de IA.
    """
    with SessionLocal() as session:
        yield session
