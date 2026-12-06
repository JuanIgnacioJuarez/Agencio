"""Configuración de la app, leída de variables de entorno o del archivo .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    entorno: str = "local"
    # La app se conecta con un rol sin privilegios, sujeto a Row-Level Security.
    database_url: str = "postgresql+psycopg://agencio_app:agencio_local@localhost:5432/agencio"
    # Las migraciones corren con el dueño de las tablas (crea tablas, políticas y permisos).
    migrations_database_url: str = "postgresql+psycopg://localhost:5432/agencio"


@lru_cache
def get_settings() -> Settings:
    return Settings()
