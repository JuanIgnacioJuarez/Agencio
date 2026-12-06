"""Sucursales y vendedores. Gestionarlos es exclusivo del dueño."""

import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import DB, Dueno, UsuarioActual
from app.api.errores import conflicto_por_unicidad
from app.core.security import cifrar_password
from app.models import Sucursal, Usuario
from app.models.enums import Rol
from app.schemas.auth import UsuarioSalida
from app.schemas.equipo import (
    SucursalCrear,
    SucursalEditar,
    SucursalSalida,
    VendedorCrear,
    VendedorEditar,
)

router = APIRouter(tags=["equipo"])


def obtener_sucursal(db: DB, sucursal_id: uuid.UUID) -> Sucursal:
    """Sucursal de la agencia de la sesión. Con RLS, una de otra agencia no existe."""
    sucursal = db.get(Sucursal, sucursal_id)
    if sucursal is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La sucursal no existe")
    return sucursal


# --- Sucursales ----------------------------------------------------------------


@router.get("/sucursales", response_model=list[SucursalSalida])
def listar_sucursales(db: DB, _: UsuarioActual) -> list[Sucursal]:
    return list(db.scalars(select(Sucursal).order_by(Sucursal.nombre)))


@router.post("/sucursales", response_model=SucursalSalida, status_code=status.HTTP_201_CREATED)
def crear_sucursal(datos: SucursalCrear, db: DB, dueno: Dueno) -> Sucursal:
    sucursal = Sucursal(agencia_id=dueno.agencia_id, **datos.model_dump())
    db.add(sucursal)
    db.commit()
    return sucursal


@router.patch("/sucursales/{sucursal_id}", response_model=SucursalSalida)
def editar_sucursal(sucursal_id: uuid.UUID, datos: SucursalEditar, db: DB, _: Dueno) -> Sucursal:
    sucursal = db.get(Sucursal, sucursal_id)
    if sucursal is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sucursal no encontrada")
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(sucursal, campo, valor)
    db.commit()
    return sucursal


# --- Vendedores ----------------------------------------------------------------


@router.get("/usuarios", response_model=list[UsuarioSalida])
def listar_usuarios(db: DB, _: Dueno) -> list[Usuario]:
    return list(db.scalars(select(Usuario).order_by(Usuario.nombre)))


@router.post("/usuarios", response_model=UsuarioSalida, status_code=status.HTTP_201_CREATED)
def crear_vendedor(datos: VendedorCrear, db: DB, dueno: Dueno) -> Usuario:
    """El dueño registra un vendedor con una contraseña inicial que este cambia al entrar."""
    obtener_sucursal(db, datos.sucursal_id)
    vendedor = Usuario(
        agencia_id=dueno.agencia_id,
        sucursal_id=datos.sucursal_id,
        nombre=datos.nombre,
        email=datos.email.lower(),
        password_hash=cifrar_password(datos.password_inicial),
        rol=Rol.VENDEDOR,
        debe_cambiar_password=True,
    )
    try:
        db.add(vendedor)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise conflicto_por_unicidad(error) from error
    return vendedor


@router.patch("/usuarios/{usuario_id}", response_model=UsuarioSalida)
def editar_vendedor(usuario_id: uuid.UUID, datos: VendedorEditar, db: DB, _: Dueno) -> Usuario:
    usuario = db.get(Usuario, usuario_id)
    if usuario is None or usuario.rol != Rol.VENDEDOR:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vendedor no encontrado")
    cambios = datos.model_dump(exclude_unset=True)
    if cambios.get("sucursal_id") is not None:
        obtener_sucursal(db, cambios["sucursal_id"])
    elif "sucursal_id" in cambios:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "El vendedor necesita sucursal")
    for campo, valor in cambios.items():
        setattr(usuario, campo, valor)
    db.commit()
    return usuario
