import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import DB, usuario_que_puede_cambiar_password
from app.api.errores import conflicto_por_unicidad
from app.core.security import (
    HASH_FALSO,
    cifrar_password,
    crear_token,
    verificar_password,
)
from app.db.session import fijar_agencia
from app.models import Agencia, Sucursal, Usuario
from app.models.enums import Rol
from app.schemas.auth import AltaAgencia, CambioPassword, Login, TokenSesion, UsuarioSalida

router = APIRouter(prefix="/auth", tags=["autenticación"])

_CREDENCIALES_INVALIDAS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="Email o contraseña incorrectos"
)


@router.post("/registro", response_model=TokenSesion, status_code=status.HTTP_201_CREATED)
def registrar_agencia(datos: AltaAgencia, db: DB) -> TokenSesion:
    """Crea una agencia con su primera sucursal y su dueño, y devuelve la sesión del dueño."""
    agencia_id = uuid.uuid4()
    # El id lo genera el backend y se fija antes de insertar: RLS deja crear la agencia
    # solo porque coincide con la agencia de la sesión.
    fijar_agencia(db, agencia_id)
    agencia = Agencia(
        id=agencia_id,
        nombre=datos.agencia_nombre,
        slug=datos.slug,
        email=datos.agencia_email,
        telefono=datos.agencia_telefono,
    )
    sucursal = Sucursal(
        agencia_id=agencia_id,
        nombre=datos.sucursal_nombre,
        direccion=datos.sucursal_direccion,
        whatsapp=datos.sucursal_whatsapp,
    )
    dueno = Usuario(
        agencia_id=agencia_id,
        nombre=datos.dueno_nombre,
        email=datos.dueno_email.lower(),
        password_hash=cifrar_password(datos.dueno_password),
        rol=Rol.DUENO,
    )
    try:
        db.add(agencia)
        db.flush()
        db.add_all([sucursal, dueno])
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise conflicto_por_unicidad(error) from error
    return TokenSesion(access_token=crear_token(dueno.id, agencia_id), debe_cambiar_password=False)


def verificar_credenciales(db: Session, email: str, password: str):
    """La fila del usuario si el email y la contraseña son válidos y está activo; si no, None.

    Tarda lo mismo exista o no el email. La usan el login y el servidor MCP.
    """
    fila = db.execute(
        text("SELECT * FROM auth_buscar_usuario(:email)"), {"email": email}
    ).one_or_none()
    if fila is None:
        verificar_password(password, HASH_FALSO)  # mismo tiempo de respuesta
        return None
    if not verificar_password(password, fila.password_hash) or not fila.activo:
        return None
    return fila


@router.post("/login", response_model=TokenSesion)
def login(datos: Login, db: DB) -> TokenSesion:
    fila = verificar_credenciales(db, datos.email, datos.password)
    if fila is None:
        raise _CREDENCIALES_INVALIDAS

    return TokenSesion(
        access_token=crear_token(fila.id, fila.agencia_id),
        debe_cambiar_password=fila.debe_cambiar_password,
    )


@router.get("/yo", response_model=UsuarioSalida)
def yo(usuario: Annotated[Usuario, Depends(usuario_que_puede_cambiar_password)]) -> Usuario:
    return usuario


@router.post("/cambiar-password", status_code=status.HTTP_204_NO_CONTENT)
def cambiar_password(
    datos: CambioPassword,
    db: DB,
    usuario: Annotated[Usuario, Depends(usuario_que_puede_cambiar_password)],
) -> None:
    if not verificar_password(datos.password_actual, usuario.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La contraseña actual no es correcta")
    if datos.password_actual == datos.password_nueva:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "La contraseña nueva tiene que ser distinta"
        )
    usuario.password_hash = cifrar_password(datos.password_nueva)
    usuario.debe_cambiar_password = False
    db.commit()
