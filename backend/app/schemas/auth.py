import uuid

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.enums import Rol

Password = Field(min_length=8, max_length=128)

# El catálogo vive en agencio.com.ar/<slug>: una agencia no puede tomar el nombre de una
# página de la plataforma.
SLUGS_RESERVADOS = frozenset(
    {
        "admin",
        "agencio",
        "api",
        "app",
        "assets",
        "ayuda",
        "cambiar-password",
        "contacto",
        "docs",
        "ingresar",
        "login",
        "media",
        "p",
        "panel",
        "precios",
        "presupuesto",
        "presupuestos",
        "privacidad",
        "publico",
        "registro",
        "soporte",
        "static",
        "terminos",
        "www",
    }
)


class Login(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenSesion(BaseModel):
    access_token: str
    token_type: str = "bearer"
    debe_cambiar_password: bool


class CambioPassword(BaseModel):
    password_actual: str = Field(max_length=128)
    password_nueva: str = Password


class AltaAgencia(BaseModel):
    """Alta de una agencia nueva con su primera sucursal y su dueño."""

    agencia_nombre: str = Field(min_length=2, max_length=120)
    slug: str = Field(
        pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$",
        min_length=3,
        max_length=60,
        description="Parte de la URL del panel público: agencio.com.ar/<slug>",
    )
    agencia_email: EmailStr
    agencia_telefono: str | None = Field(default=None, max_length=30)
    sucursal_nombre: str = Field(min_length=2, max_length=120)
    sucursal_direccion: str = Field(min_length=2, max_length=200)
    sucursal_whatsapp: str | None = Field(default=None, max_length=30)
    dueno_nombre: str = Field(min_length=2, max_length=120)
    dueno_email: EmailStr
    dueno_password: str = Password

    @field_validator("slug")
    @classmethod
    def _slug_libre(cls, valor: str) -> str:
        if valor in SLUGS_RESERVADOS:
            raise ValueError("Ese nombre está reservado por la plataforma: elegí otro")
        return valor


class UsuarioSalida(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    agencia_id: uuid.UUID
    sucursal_id: uuid.UUID | None
    nombre: str
    email: str
    rol: Rol
    activo: bool
    debe_cambiar_password: bool
