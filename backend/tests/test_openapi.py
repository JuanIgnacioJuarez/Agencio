"""Los tipos del frontend salen de frontend/openapi.json: tiene que coincidir con la API."""

from scripts.exportar_openapi import DESTINO, esquema_en_texto


def test_el_esquema_del_frontend_esta_al_dia():
    assert DESTINO.read_text(encoding="utf-8") == esquema_en_texto(), (
        "La API cambió: corré `uv run python -m scripts.exportar_openapi` "
        "y después `npm run tipos` en frontend/"
    )
