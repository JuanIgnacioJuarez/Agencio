"""Cliente de la API de Claude, como dependencia de FastAPI (los tests lo reemplazan)."""

from functools import lru_cache

import anthropic

from app.core.config import get_settings


@lru_cache
def get_cliente_ia() -> anthropic.Anthropic:
    # Sin clave explícita (None), el SDK la resuelve solo: ANTHROPIC_API_KEY o `ant auth login`.
    # El SDK ya reintenta los errores transitorios (2 veces por defecto).
    # Una clave vacía en el .env (ANTHROPIC_API_KEY=) cuenta como "sin clave".
    clave = get_settings().anthropic_api_key or None
    # 60 s por llamada: el asistente usa un modelo más grande que razona antes de responder.
    return anthropic.Anthropic(api_key=clave, timeout=60.0)
