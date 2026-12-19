"""Dónde se guardan los archivos (fotos y logos): una carpeta local o Cloudflare R2.

La API no sabe cuál usa: pide `get_almacen()` y llama a guardar, borrar, url y leer. En los
tests se reemplaza por uno en memoria.

R2 habla el mismo protocolo que Amazon S3, por eso se usa boto3 apuntando al endpoint
de Cloudflare. No cobra por la transferencia de salida, que es lo que más pesa en un
catálogo de fotos.
"""

from functools import lru_cache
from pathlib import Path
from typing import Protocol

import boto3

from app.core.config import get_settings

# Las rutas llevan el id de la foto: un archivo nunca cambia, así que el navegador y la
# CDN pueden guardarlo para siempre.
CACHE_INMUTABLE = "public, max-age=31536000, immutable"


class Almacen(Protocol):
    def guardar(self, ruta: str, datos: bytes, tipo: str) -> None: ...
    def borrar(self, ruta: str) -> None: ...
    def url(self, ruta: str) -> str: ...
    def leer(self, ruta: str) -> bytes | None: ...  # None si no existe


class AlmacenLocal:
    """Carpeta del disco. Solo para desarrollo: la API la sirve en /media."""

    def __init__(self, carpeta: str | Path, url_base: str):
        self.carpeta = Path(carpeta).resolve()
        self.url_base = url_base.rstrip("/")

    def _archivo(self, ruta: str) -> Path:
        archivo = (self.carpeta / ruta).resolve()
        if not archivo.is_relative_to(self.carpeta):  # nunca fuera de la carpeta
            raise ValueError(f"Ruta inválida: {ruta}")
        return archivo

    def guardar(self, ruta: str, datos: bytes, tipo: str) -> None:
        archivo = self._archivo(ruta)
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_bytes(datos)

    def borrar(self, ruta: str) -> None:
        self._archivo(ruta).unlink(missing_ok=True)

    def url(self, ruta: str) -> str:
        return f"{self.url_base}/{ruta}"

    def leer(self, ruta: str) -> bytes | None:
        archivo = self._archivo(ruta)
        return archivo.read_bytes() if archivo.is_file() else None


class AlmacenR2:
    def __init__(
        self, account_id: str, access_key_id: str, secret: str, bucket: str, url_publica: str
    ):
        self.bucket = bucket
        self.url_publica = url_publica.rstrip("/")
        self.cliente = boto3.client(
            "s3",
            endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret,
            region_name="auto",
        )

    def guardar(self, ruta: str, datos: bytes, tipo: str) -> None:
        self.cliente.put_object(
            Bucket=self.bucket, Key=ruta, Body=datos, ContentType=tipo, CacheControl=CACHE_INMUTABLE
        )

    def borrar(self, ruta: str) -> None:
        self.cliente.delete_object(Bucket=self.bucket, Key=ruta)

    def url(self, ruta: str) -> str:
        return f"{self.url_publica}/{ruta}"

    def leer(self, ruta: str) -> bytes | None:
        try:
            respuesta = self.cliente.get_object(Bucket=self.bucket, Key=ruta)
        except self.cliente.exceptions.NoSuchKey:
            return None
        return respuesta["Body"].read()


@lru_cache
def get_almacen() -> Almacen:
    s = get_settings()
    if s.almacen == "r2":
        return AlmacenR2(
            account_id=s.r2_account_id,
            access_key_id=s.r2_access_key_id,
            secret=s.r2_secret_access_key,
            bucket=s.r2_bucket,
            url_publica=s.r2_url_publica,
        )
    return AlmacenLocal(s.media_dir, s.media_url)
