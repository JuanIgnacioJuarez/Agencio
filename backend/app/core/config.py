"""Configuración de la app, leída de variables de entorno o del archivo .env."""

from functools import lru_cache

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

    @model_validator(mode="after")
    def _secreto_propio_fuera_de_local(self) -> "Settings":
        if self.entorno != "local" and self.jwt_secret == JWT_SECRET_LOCAL:
            raise ValueError("JWT_SECRET es obligatorio fuera del entorno local")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
