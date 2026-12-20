"""Escribe el esquema OpenAPI de la API en frontend/openapi.json.

De ahí el frontend genera sus tipos (`npm run tipos`). Lo corre quien cambie la API:
`tests/test_openapi.py` falla si el archivo quedó viejo.

    uv run python -m scripts.exportar_openapi
"""

import json
from pathlib import Path

from app.main import app

DESTINO = Path(__file__).resolve().parents[2] / "frontend" / "openapi.json"


def esquema_en_texto() -> str:
    return json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n"


if __name__ == "__main__":
    DESTINO.write_text(esquema_en_texto(), encoding="utf-8")
    print(f"Esquema escrito en {DESTINO}")
