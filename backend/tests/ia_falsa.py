"""Cliente falso de Claude para los tests: gratis, rápido y determinista."""

from contextlib import contextmanager
from types import SimpleNamespace

from app.ia.cliente import get_cliente_ia
from app.main import app


class ClienteFalso:
    """Imita anthropic.Anthropic().messages.create y guarda lo que se le mandó."""

    def __init__(self, texto: str, stop_reason="end_turn", error: Exception | None = None):
        self.pedidos: list[dict] = []
        self.messages = self
        self._stop_reason = stop_reason
        self._texto = texto
        self._error = error

    def create(self, **pedido):
        self.pedidos.append(pedido)
        if self._error:
            raise self._error
        return SimpleNamespace(
            content=[
                SimpleNamespace(type="thinking", thinking=""),
                SimpleNamespace(type="text", text=self._texto),
            ],
            stop_reason=self._stop_reason,
            usage=SimpleNamespace(
                input_tokens=420,
                output_tokens=180,
                cache_creation_input_tokens=0,
                cache_read_input_tokens=0,
            ),
            _request_id="req_prueba",
        )


@contextmanager
def usando(cliente_ia: ClienteFalso):
    """Reemplaza el cliente de IA de la app mientras dura el bloque."""
    app.dependency_overrides[get_cliente_ia] = lambda: cliente_ia
    try:
        yield cliente_ia
    finally:
        app.dependency_overrides.pop(get_cliente_ia, None)
