from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import (
    agencia,
    asistente,
    auth,
    clientes,
    consignaciones,
    equipo,
    fotos,
    ia,
    importaciones,
    metricas,
    notificaciones,
    paginas,
    presupuestos,
    publico,
    senas,
    textos,
    vehiculos,
    ventas,
)
from app.core.config import get_settings
from app.db.session import get_db

app = FastAPI(title="Agencio API", version="0.1.0")

# El frontend corre en otro origen (Vite en :5173, el sitio en producción): el navegador
# solo le deja leer las respuestas si la API lo autoriza. Solo ese origen, nunca "*".
# La sesión va en el header Authorization, no en cookies: no hacen falta credenciales.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().origenes_permitidos,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    # Para que el frontend pueda leer el motivo de un 403 y el nombre del PDF.
    expose_headers=["X-Motivo", "Content-Disposition"],
)

app.include_router(auth.router)
app.include_router(equipo.router)
app.include_router(agencia.router)
app.include_router(vehiculos.router)
app.include_router(fotos.router)
app.include_router(ia.router)
app.include_router(importaciones.router)
app.include_router(clientes.router)
app.include_router(presupuestos.router)
app.include_router(textos.router)
app.include_router(asistente.router)
app.include_router(publico.router)
app.include_router(paginas.router)
app.include_router(notificaciones.router)
app.include_router(senas.router)
app.include_router(consignaciones.router)
app.include_router(ventas.router)
app.include_router(metricas.router)

# En desarrollo las fotos se guardan en una carpeta y las sirve la API. En producción
# están en R2 y las sirve Cloudflare: la API no las toca.
if get_settings().almacen == "local":
    carpeta = Path(get_settings().media_dir)
    carpeta.mkdir(exist_ok=True)
    app.mount("/media", StaticFiles(directory=carpeta), name="media")


@app.get("/health", tags=["sistema"])
def health(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    """Indica si la API está viva y puede hablar con la base."""
    db.execute(text("select 1"))
    return {"estado": "ok", "base": "ok"}
