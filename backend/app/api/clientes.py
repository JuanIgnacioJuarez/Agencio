"""Clientes de la agencia.

Permisos (docs, "Roles y permisos"): el dueño ve y edita todos; el vendedor, solo los
que cargó él. Para el vendedor, un cliente ajeno no existe (404), igual que un
vehículo de otra agencia.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import Select, and_, or_, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import DB, UsuarioActual
from app.db.texto import contiene
from app.models import Cliente, Usuario
from app.models.enums import Rol
from app.schemas.cliente import ClienteCrear, ClienteEditar, ClienteSalida, normalizar_dni

router = APIRouter(prefix="/clientes", tags=["clientes"])

DNI_REPETIDO = "uq_cliente_agencia_dni"


def visibles(usuario: Usuario) -> Select[tuple[Cliente]]:
    """Clientes que el usuario puede ver. RLS ya limita a la agencia; esto, al vendedor."""
    consulta = select(Cliente)
    if usuario.rol != Rol.DUENO:
        consulta = consulta.where(Cliente.usuario_id == usuario.id)
    return consulta


def obtener_cliente(db: DB, usuario: Usuario, cliente_id: uuid.UUID) -> Cliente:
    cliente = db.scalar(visibles(usuario).where(Cliente.id == cliente_id))
    if cliente is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente no encontrado")
    return cliente


def _dni_repetido(db: DB, error: IntegrityError, usuario: Usuario) -> HTTPException:
    db.rollback()
    restriccion = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
    if restriccion != DNI_REPETIDO:
        raise error
    mensaje = "Ya hay un cliente con ese DNI"
    if usuario.rol != Rol.DUENO:
        # Docs: el dueño decide a qué vendedor queda asignado.
        mensaje += " cargado por otro vendedor: pedile al dueño que te lo asigne"
    return HTTPException(status.HTTP_409_CONFLICT, mensaje)


@router.get("", response_model=list[ClienteSalida])
def listar(
    db: DB,
    usuario: UsuarioActual,
    buscar: Annotated[str | None, Query(max_length=80)] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desde: Annotated[int, Query(ge=0)] = 0,
):
    """Busca por nombre, apellido, DNI o teléfono."""
    consulta = visibles(usuario)
    if buscar and buscar.strip():
        consulta = consulta.where(filtro_de_busqueda(buscar))
    consulta = consulta.order_by(Cliente.apellido, Cliente.nombre, Cliente.id)
    return list(db.scalars(consulta.offset(desde).limit(limite)))


def filtro_de_busqueda(texto: str):
    """Cada palabra tiene que aparecer en el nombre, el apellido o el teléfono; o es el DNI."""
    por_nombre = and_(
        *(
            or_(
                contiene(Cliente.nombre, palabra),
                contiene(Cliente.apellido, palabra),
                contiene(Cliente.telefono, palabra),
            )
            for palabra in texto.split()[:4]
        )
    )
    try:
        dni = normalizar_dni(texto)
    except ValueError:
        return por_nombre
    return or_(Cliente.dni == dni, por_nombre)


@router.get("/{cliente_id}", response_model=ClienteSalida)
def ver(cliente_id: uuid.UUID, db: DB, usuario: UsuarioActual):
    return obtener_cliente(db, usuario, cliente_id)


@router.post("", response_model=ClienteSalida, status_code=status.HTTP_201_CREATED)
def crear(datos: ClienteCrear, db: DB, usuario: UsuarioActual) -> Cliente:
    cliente = Cliente(agencia_id=usuario.agencia_id, usuario_id=usuario.id, **datos.model_dump())
    db.add(cliente)
    try:
        db.commit()
    except IntegrityError as error:
        raise _dni_repetido(db, error, usuario) from error
    return cliente


@router.patch("/{cliente_id}", response_model=ClienteSalida)
def editar(cliente_id: uuid.UUID, datos: ClienteEditar, db: DB, usuario: UsuarioActual):
    cliente = obtener_cliente(db, usuario, cliente_id)
    cambios = datos.model_dump(exclude_unset=True)
    obligatorios = ("nombre", "apellido", "usuario_id")
    vacios = sorted(c for c in obligatorios if c in cambios and cambios[c] is None)
    if vacios:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"Estos campos no pueden quedar vacíos: {vacios}"
        )
    if cambios.get("usuario_id") not in (None, cliente.usuario_id):
        _validar_asignacion(db, usuario, cambios["usuario_id"])
    for campo, valor in cambios.items():
        setattr(cliente, campo, valor)
    try:
        db.commit()
    except IntegrityError as error:
        raise _dni_repetido(db, error, usuario) from error
    return cliente


def _validar_asignacion(db: DB, usuario: Usuario, usuario_id: uuid.UUID) -> None:
    """Pasar un cliente a otro vendedor: solo el dueño, y a alguien activo de la agencia.

    Lo que ya tenía (presupuestos, señas, ventas) queda con quien lo hizo; desde ahora el
    cliente lo ve y lo atiende el nuevo.
    """
    if usuario.rol != Rol.DUENO:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el dueño puede asignar el cliente")
    destino = db.get(Usuario, usuario_id)  # con RLS, uno de otra agencia no existe
    if destino is None or not destino.activo:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "El vendedor no existe o está dado de baja"
        )
