import re
import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator


def normalizar_dni(valor: str | None) -> str | None:
    """'30.123.456' -> '30123456'. Un DNI argentino tiene 7 u 8 dígitos."""
    if valor is None or not valor.strip():
        return None
    dni = re.sub(r"[.\s-]", "", valor)
    if not re.fullmatch(r"\d{7,8}", dni):
        raise ValueError("El DNI tiene que tener 7 u 8 números")
    return dni


class _CamposCliente(BaseModel):
    @field_validator("dni", check_fields=False)
    @classmethod
    def _dni(cls, valor: str | None) -> str | None:
        return normalizar_dni(valor)


class ClienteCrear(_CamposCliente):
    nombre: str = Field(min_length=1, max_length=80)
    apellido: str = Field(min_length=1, max_length=80)
    dni: str | None = Field(default=None, max_length=15)
    telefono: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    notas: str | None = Field(default=None, max_length=2000)


class ClienteEditar(_CamposCliente):
    nombre: str | None = Field(default=None, min_length=1, max_length=80)
    apellido: str | None = Field(default=None, min_length=1, max_length=80)
    dni: str | None = Field(default=None, max_length=15)
    telefono: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    notas: str | None = Field(default=None, max_length=2000)
    # A qué usuario queda asignado. Solo lo cambia el dueño.
    usuario_id: uuid.UUID | None = None


class ClienteSalida(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    usuario_id: uuid.UUID
    nombre: str
    apellido: str
    dni: str | None
    telefono: str | None
    email: str | None
    notas: str | None
    creado_en: datetime
