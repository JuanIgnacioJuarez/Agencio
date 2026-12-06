"""Contraseñas cifradas con Argon2 y tokens de sesión firmados (JWT)."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

_hasher = PasswordHash.recommended()  # Argon2id
_ALGORITMO = "HS256"

# Hash de una contraseña cualquiera: si el email no existe se verifica contra este,
# así el login tarda lo mismo y no revela qué emails están registrados.
HASH_FALSO = _hasher.hash("contraseña-falsa-para-igualar-tiempos")


def cifrar_password(password: str) -> str:
    return _hasher.hash(password)


def verificar_password(password: str, password_hash: str) -> bool:
    return _hasher.verify(password, password_hash)


def crear_token(usuario_id: uuid.UUID, agencia_id: uuid.UUID) -> str:
    """Token de sesión. Solo identifica al usuario y su agencia.

    El rol y si el usuario sigue activo se leen de la base en cada request, así un
    vendedor desactivado o un cambio de rol rigen de inmediato.
    """
    settings = get_settings()
    ahora = datetime.now(UTC)
    datos = {
        "sub": str(usuario_id),
        "agencia_id": str(agencia_id),
        "iat": ahora,
        "exp": ahora + timedelta(minutes=settings.jwt_minutos_validez),
    }
    return jwt.encode(datos, settings.jwt_secret, algorithm=_ALGORITMO)


class TokenInvalido(Exception):
    pass


def leer_token(token: str) -> tuple[uuid.UUID, uuid.UUID]:
    """Devuelve (usuario_id, agencia_id) o lanza TokenInvalido."""
    try:
        datos = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[_ALGORITMO],
            options={"require": ["sub", "agencia_id", "exp"]},
        )
        return uuid.UUID(datos["sub"]), uuid.UUID(datos["agencia_id"])
    except (jwt.PyJWTError, ValueError) as error:
        raise TokenInvalido from error
