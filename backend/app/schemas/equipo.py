"""Sucursales y vendedores de la agencia."""

import uuid

from pydantic import BaseModel, EmailStr, Field

from app.schemas.auth import Password


class SucursalCrear(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    direccion: str = Field(min_length=2, max_length=200)
    telefono: str | None = Field(default=None, max_length=30)
    whatsapp: str | None = Field(default=None, max_length=30)


class SucursalEditar(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    direccion: str | None = Field(default=None, min_length=2, max_length=200)
    telefono: str | None = Field(default=None, max_length=30)
    whatsapp: str | None = Field(default=None, max_length=30)


class SucursalSalida(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    nombre: str
    direccion: str
    telefono: str | None
    whatsapp: str | None


class VendedorCrear(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    email: EmailStr
    sucursal_id: uuid.UUID
    password_inicial: str = Password


class VendedorEditar(BaseModel):
    """Los vendedores se desactivan, nunca se borran."""

    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    sucursal_id: uuid.UUID | None = None
    activo: bool | None = None
