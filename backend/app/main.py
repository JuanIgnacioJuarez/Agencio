from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI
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
    metricas,
    notificaciones,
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

app.include_router(auth.router)
app.include_router(equipo.router)
app.include_router(agencia.router)
app.include_router(vehiculos.router)
app.include_router(fotos.router)
app.include_router(ia.router)
app.include_router(clientes.router)
app.include_router(presupuestos.router)
app.include_router(textos.router)
app.include_router(asistente.router)
app.include_router(publico.router)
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
