"""Nombres para mostrar en las listas de operaciones (presupuestos, señas, ventas, consignaciones).

Las operaciones guardan ids. Sin los nombres, una pantalla tendría que pedir cada
cliente y cada vehículo aparte: hasta dos pedidos por fila.
"""

import uuid
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Cliente, Usuario, Vehiculo


def precargar(
    db: Session,
    operaciones: Iterable[object],
    *,
    cliente: str = "cliente_id",
    usuario: str | None = "usuario_id",
) -> None:
    """Trae clientes, vehículos y usuarios de una página en tres consultas.

    Quedan en la sesión: después, db.get los encuentra sin volver a la base. `cliente`
    y `usuario` nombran el campo de cada uno (la consignación tiene consignante y no
    tiene usuario).
    """
    filas = list(operaciones)
    for modelo, campo in ((Cliente, cliente), (Vehiculo, "vehiculo_id"), (Usuario, usuario)):
        if campo is None:
            continue
        ids = {getattr(f, campo) for f in filas}
        if ids:
            db.scalars(select(modelo).where(modelo.id.in_(ids))).all()


def nombre_cliente(db: Session, cliente_id: uuid.UUID) -> str:
    cliente = db.get(Cliente, cliente_id)
    return f"{cliente.nombre} {cliente.apellido}"


def nombre_vehiculo(db: Session, vehiculo_id: uuid.UUID) -> str:
    vehiculo = db.get(Vehiculo, vehiculo_id)
    return f"{vehiculo.marca} {vehiculo.modelo} {vehiculo.anio}"


def nombre_usuario(db: Session, usuario_id: uuid.UUID) -> str:
    return db.get(Usuario, usuario_id).nombre
