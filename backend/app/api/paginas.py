"""Las páginas públicas con las etiquetas de la vista previa ya puestas.

Al compartir un link, WhatsApp pide la página y lee sus etiquetas `og:` (título, texto y
foto) sin ejecutar JavaScript: con el `index.html` del frontend, igual para todos, no hay
qué mostrar. Acá se devuelve ese mismo `index.html` con las etiquetas del vehículo.

El sitio es estático y deriva a estas rutas solo las públicas (README, "Vista previa de
los links"); el navegador recibe la misma página de siempre.

Los datos salen de los endpoints de `publico`, con sus mismos límites.
"""

import re
import time
import uuid
from dataclasses import dataclass
from html import escape

import httpx
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import HTMLResponse

from app.api import publico
from app.api.deps import DB
from app.archivos_foto import ruta_previa
from app.core.config import get_settings
from app.imagenes import PREVIA_ALTO, PREVIA_ANCHO
from app.models.enums import Combustible, Transmision
from app.pdf_presupuesto import plata
from app.schemas.publico import DatosVehiculoPublico

# Fuera del OpenAPI: no las llama el frontend, las pide el sitio.
router = APIRouter(prefix="/paginas", include_in_schema=False)

SEGUNDOS_EN_MEMORIA = 60  # tras publicar un frontend nuevo, lo que tarda en verse
_CANDIDATOS = 12  # de los más nuevos, cuántos se miran para encontrar uno con foto

_ETIQUETAS = {
    Combustible.DIESEL: "Diésel",
    Combustible.GNC: "GNC",
    Combustible.HIBRIDO: "Híbrido",
    Combustible.ELECTRICO: "Eléctrico",
    Transmision.AUTOMATICA: "Automática",
}


# --- El index.html del frontend ------------------------------------------------------------

_guardado: tuple[float, str] | None = None  # (hasta cuándo sirve, el HTML)


def _bajar() -> str:
    respuesta = httpx.get(f"{get_settings().url_sitio.rstrip('/')}/index.html", timeout=5)
    respuesta.raise_for_status()
    return respuesta.text


def plantilla() -> str:
    global _guardado
    if _guardado and time.monotonic() < _guardado[0]:
        return _guardado[1]
    try:
        html = _bajar()
    except httpx.HTTPError as error:
        # Si el sitio no contesta, la última copia sirve igual.
        if _guardado:
            return _guardado[1]
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Probá de nuevo en un momento"
        ) from error
    _guardado = (time.monotonic() + SEGUNDOS_EN_MEMORIA, html)
    return html


# --- Las etiquetas -------------------------------------------------------------------------


@dataclass(frozen=True)
class Previa:
    titulo: str
    texto: str
    agencia: str
    camino: str
    foto: str | None = None  # URL de la original
    privada: bool = False


def _etiquetas(p: Previa) -> str:
    """Todo lo que cargó una persona va escapado: es HTML."""
    og = {
        "og:type": "website",
        "og:locale": "es_AR",
        "og:site_name": p.agencia,
        "og:title": p.titulo,
        "og:description": p.texto,
        "og:url": f"{get_settings().url_sitio.rstrip('/')}{p.camino}",
    }
    if p.foto:
        og |= {
            "og:image": ruta_previa(p.foto),
            "og:image:type": "image/jpeg",
            "og:image:width": str(PREVIA_ANCHO),
            "og:image:height": str(PREVIA_ALTO),
        }
    lineas = [
        f"<title>{escape(p.titulo)}</title>",
        f'<meta name="description" content="{escape(p.texto)}" />',
        *(f'<meta property="{k}" content="{escape(v)}" />' for k, v in og.items()),
        f'<meta name="twitter:card" content="{"summary_large_image" if p.foto else "summary"}" />',
    ]
    if p.privada:
        lineas.append('<meta name="robots" content="noindex" />')
    return "\n    ".join(lineas)


def _responder(previa: Previa | None, codigo: int = status.HTTP_200_OK) -> HTMLResponse:
    html = plantilla()
    if previa:
        etiquetas = _etiquetas(previa)
        # Con una función: en un texto, re.sub interpretaría las barras invertidas.
        html = re.sub(r"<title>.*?</title>", lambda _: etiquetas, html, count=1, flags=re.S)
    # El HTML nombra los archivos de cada versión del frontend: que no quede uno viejo.
    headers = {"Cache-Control": "no-cache"}
    if previa and previa.privada:
        headers = {"Cache-Control": "private, no-store", "X-Robots-Tag": "noindex"}
    return HTMLResponse(html, status_code=codigo, headers=headers)


def _nombre(v: DatosVehiculoPublico) -> str:
    return f"{v.marca} {v.modelo} {v.anio}"


def _resumen(v: DatosVehiculoPublico) -> str:
    km = f"{v.kilometraje:,}".replace(",", ".")
    partes = [v.version, f"{km} km"]
    partes += [_ETIQUETAS.get(e, e.value.capitalize()) for e in (v.transmision, v.combustible)]
    return " · ".join(p for p in partes if p)


# --- Páginas -------------------------------------------------------------------------------
# Si no se encuentra, va la página igual (con 404): el frontend muestra su aviso.


@router.get("/p/{token}")
def pagina_presupuesto(token: str, db: DB, almacen: publico.AlmacenDep) -> HTMLResponse:
    """Sin el precio ni el nombre del cliente: la vista previa queda a la vista de todos
    en cualquier chat al que se reenvíe el link."""
    try:
        dato = publico.ver_presupuesto(token, db, almacen)
    except HTTPException:
        return _responder(None, status.HTTP_404_NOT_FOUND)
    p, agencia = dato.presupuesto, dato.agencia.nombre
    return _responder(
        Previa(
            titulo=f"Presupuesto: {_nombre(p.vehiculo)}" if p else "Presupuesto",
            texto=f"{_resumen(p.vehiculo)} · {agencia}" if p else agencia,
            agencia=agencia,
            camino=f"/p/{token}",
            foto=p.fotos[0] if p and p.fotos else None,
            privada=True,
        )
    )


@router.get("/{slug}")
def pagina_catalogo(slug: str, db: DB, almacen: publico.AlmacenDep) -> HTMLResponse:
    try:
        agencia = publico.ver_agencia(slug, db, almacen)
    except HTTPException:
        return _responder(None, status.HTTP_404_NOT_FOUND)
    foto = None
    if not agencia.pausada:
        recientes = publico.catalogo(slug, db, almacen, limite=_CANDIDATOS).vehiculos
        foto = next((v.portada_url for v in recientes if v.portada_url), None)
    return _responder(
        Previa(
            titulo=agencia.nombre,
            texto="Autos y motos usados",
            agencia=agencia.nombre,
            camino=f"/{agencia.slug}",
            foto=foto,
        )
    )


@router.get("/{slug}/{vehiculo_id}")
def pagina_vehiculo(
    slug: str, vehiculo_id: str, db: DB, almacen: publico.AlmacenDep
) -> HTMLResponse:
    try:
        agencia = publico.ver_agencia(slug, db, almacen)
        v = publico.ver_vehiculo(slug, uuid.UUID(vehiculo_id), db, almacen)
    except (HTTPException, ValueError):  # ValueError: el id está cortado o mal copiado
        return _responder(None, status.HTTP_404_NOT_FOUND)
    precio = plata(v.precio, v.moneda_precio).removesuffix(",00")
    return _responder(
        Previa(
            titulo=f"{_nombre(v)} · {precio}",
            texto=f"{_resumen(v)} · {agencia.nombre}",
            agencia=agencia.nombre,
            camino=f"/{agencia.slug}/{v.id}",
            foto=v.fotos[0] if v.fotos else None,
        )
    )
