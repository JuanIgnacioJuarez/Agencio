"""Datos de la agencia: los que aparecen en el panel público y en los presupuestos."""

from pydantic import BaseModel, EmailStr, Field, model_validator


class AgenciaSalida(BaseModel):
    nombre: str
    slug: str
    email: str
    telefono: str | None
    whatsapp: str | None
    logo_url: str | None


class AgenciaEditar(BaseModel):
    """El slug no se cambia: rompería los links que ya se compartieron."""

    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    telefono: str | None = Field(default=None, max_length=30)
    whatsapp: str | None = Field(default=None, max_length=30)

    @model_validator(mode="after")
    def _obligatorios(self):
        # Teléfono y WhatsApp se pueden borrar con null; nombre y email, no.
        for campo in ("nombre", "email"):
            if campo in self.model_fields_set and getattr(self, campo) is None:
                raise ValueError(f"La agencia necesita {campo}")
        return self
