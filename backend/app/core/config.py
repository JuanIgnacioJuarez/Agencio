"""Configuración de la app, leída de variables de entorno o del archivo .env."""

from decimal import Decimal
from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

JWT_SECRET_LOCAL = "solo-para-desarrollo-local-cambiar-en-produccion"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    entorno: str = "local"
    # La app se conecta con un rol sin privilegios, sujeto a Row-Level Security.
    database_url: str = "postgresql+psycopg://agencio_app:agencio_local@localhost:5432/agencio"
    # Las migraciones corren con el dueño de las tablas (crea tablas, políticas y permisos).
    migrations_database_url: str = "postgresql+psycopg://localhost:5432/agencio"

    # Firma de los tokens de sesión. En producción tiene que ser un secreto largo y aleatorio.
    jwt_secret: str = JWT_SECRET_LOCAL
    jwt_minutos_validez: int = 12 * 60  # una jornada de trabajo

    # API de Claude. Sin clave, el SDK busca ANTHROPIC_API_KEY o un login de `ant auth login`.
    anthropic_api_key: str | None = None
    # Modelo chico y económico para tareas simples (docs, "El asistente Agencio").
    modelo_descripciones: str = "claude-haiku-5-5"
    modelo_carga_rapida: str = "claude-haiku-5-5"
    modelo_importacion: str = "claude-haiku-5-5"
    # Modelo más capaz para el asistente interno, que decide qué herramientas usar.
    modelo_asistente: str = "claude-sonnet-5-5"
    # Resumir una conversación larga es una tarea simple: Haiku alcanza.
    modelo_resumen: str = "claude-haiku-5-5"

    # Límite de gasto de IA por agencia y por mes, en USD (semana 7). Una conversación del
    # asistente cuesta ~USD 0,02: 10 USD son unas 500. Se revisa al fijar el precio.
    limite_ia_usd_mensual: Decimal = Decimal("10")

    # Servidor MCP local (semana 6): con qué usuario de Agencio opera. Van en backend/.env,
    # nunca en la configuración del cliente MCP ni en git.
    mcp_email: str | None = None
    mcp_password: str | None = None

    # Fotos. En local se guardan en una carpeta y las sirve la propia API; en producción,
    # en Cloudflare R2 (compatible con S3), servidas por el dominio público del bucket.
    almacen: Literal["local", "r2"] = "local"
    media_dir: str = "media"
    media_url: str = "http://localhost:8000/media"
    r2_account_id: str | None = None
    r2_access_key_id: str | None = None
    r2_secret_access_key: str | None = None
    r2_bucket: str | None = None
    r2_url_publica: str | None = None  # p. ej. https://fotos.agencio.com.ar

    # Dirección del sitio (frontend), para los links que van en los PDF: el catálogo
    # (<url_sitio>/<slug>) y el presupuesto online (<url_sitio>/p/<token>).
    url_sitio: str = "http://localhost:5173"
    # Orígenes que pueden llamar a la API desde el navegador (CORS). Sin configurar, el
    # del sitio. En local se puede sumar otro, p. ej. ORIGENES_EXTRA='["http://127.0.0.1:5173"]'.
    origenes_extra: list[str] = []

    @property
    def origenes_permitidos(self) -> list[str]:
        return [self.url_sitio.rstrip("/"), *self.origenes_extra]

    @model_validator(mode="after")
    def _secreto_propio_fuera_de_local(self) -> "Settings":
        if self.entorno != "local" and self.jwt_secret == JWT_SECRET_LOCAL:
            raise ValueError("JWT_SECRET es obligatorio fuera del entorno local")
        if self.entorno != "local" and self.almacen != "r2":
            raise ValueError("Fuera del entorno local las fotos van en R2 (ALMACEN=r2)")
        if self.almacen == "r2":
            faltan = [
                nombre.upper()
                for nombre in (
                    "r2_account_id",
                    "r2_access_key_id",
                    "r2_secret_access_key",
                    "r2_bucket",
                    "r2_url_publica",
                )
                if not getattr(self, nombre)
            ]
            if faltan:
                raise ValueError(f"Faltan variables de R2: {', '.join(faltan)}")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
