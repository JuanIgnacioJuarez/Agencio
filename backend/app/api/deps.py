"""Dependencias compartidas: sesión de base, usuario logueado y permisos por rol.

Acá se cumple la regla central del proyecto: la agencia sale siempre del token de
sesión, nunca de lo que mande el cliente. Una vez fijada, RLS hace el resto.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import TokenInvalido, leer_token
from app.db.session import fijar_agencia, get_db
from app.models import Usuario
from app.models.enums import Rol

DB = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False)

# El frontend distingue por este header el 403 de "cambiá la contraseña" (lleva a esa
# pantalla) de un 403 de permisos (muestra el mensaje). El texto puede cambiar; el código no.
MOTIVO_CAMBIAR_PASSWORD = {"X-Motivo": "cambiar_password"}

_NO_AUTENTICADO = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Sesión inválida o vencida",
    headers={"WWW-Authenticate": "Bearer"},
)


def _usuario_del_token(
    db: DB,
    credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Usuario:
    if credenciales is None:
        raise _NO_AUTENTICADO
    try:
        usuario_id, agencia_id = leer_token(credenciales.credentials)
    except TokenInvalido:
        raise _NO_AUTENTICADO from None

    fijar_agencia(db, agencia_id)
    usuario = db.get(Usuario, usuario_id)  # con RLS: solo lo encuentra si es de esa agencia
    if usuario is None or not usuario.activo:
        raise _NO_AUTENTICADO
    return usuario


def usuario_que_puede_cambiar_password(
    usuario: Annotated[Usuario, Depends(_usuario_del_token)],
) -> Usuario:
    """Usuario logueado, aunque todavía tenga que cambiar la contraseña inicial."""
    return usuario


def usuario_actual(usuario: Annotated[Usuario, Depends(_usuario_del_token)]) -> Usuario:
    """Usuario logueado y habilitado para operar."""
    if usuario.debe_cambiar_password:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenés que cambiar la contraseña inicial antes de continuar",
            headers=MOTIVO_CAMBIAR_PASSWORD,
        )
    return usuario


def solo_dueno(usuario: Annotated[Usuario, Depends(usuario_actual)]) -> Usuario:
    if usuario.rol != Rol.DUENO:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Solo el dueño de la agencia puede hacer esto"
        )
    return usuario


UsuarioActual = Annotated[Usuario, Depends(usuario_actual)]
Dueno = Annotated[Usuario, Depends(solo_dueno)]
