"""Cliente falso de Claude para los tests: gratis, rápido y determinista."""

import copy
from contextlib import contextmanager
from types import SimpleNamespace

from anthropic.types import TextBlock, ThinkingBlock, ToolUseBlock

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


class ClienteGuionado:
    """Cliente falso para el asistente: devuelve una respuesta preparada por cada llamada.

    Cada turno es una lista de bloques reales del SDK (texto, herramienta, razonamiento).
    Si el último bloque pide una herramienta, el stop_reason es "tool_use".
    """

    def __init__(self, *turnos: list):
        self.pedidos: list[dict] = []
        self.messages = self
        self._turnos = list(turnos)

    def create(self, **pedido):
        # Copia profunda: el asistente sigue agregando mensajes a la misma lista.
        self.pedidos.append(copy.deepcopy(pedido))
        bloques = self._turnos.pop(0) if len(self._turnos) > 1 else self._turnos[0]
        pide_herramienta = any(b.type == "tool_use" for b in bloques)
        return SimpleNamespace(
            content=bloques,
            stop_reason="tool_use" if pide_herramienta else "end_turn",
            usage=SimpleNamespace(
                input_tokens=3000,
                output_tokens=200,
                cache_creation_input_tokens=0,
                cache_read_input_tokens=0,
            ),
            _request_id="req_prueba",
        )


def texto(contenido: str) -> TextBlock:
    return TextBlock(type="text", text=contenido)


def razonamiento() -> ThinkingBlock:
    return ThinkingBlock(type="thinking", thinking="", signature="firma-de-prueba")


def herramienta(nombre: str, entrada: dict, id_: str = "toolu_1") -> ToolUseBlock:
    return ToolUseBlock(type="tool_use", id=id_, name=nombre, input=entrada)
