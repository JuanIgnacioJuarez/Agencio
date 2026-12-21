"""Una llamada a Claude con su registro de uso.

Todas las funciones de IA pasan por acá, así cada llamada queda medida (tokens, costo,
latencia) sin guardar nunca su contenido.
"""

import logging
import time
from dataclasses import dataclass

import anthropic
from sqlalchemy.orm import Session

from app.ia.costos import costo_usd
from app.ia.limite import gastado_en_el_mes, limite_de, proximo_mes
from app.models import UsoIA, Usuario

log = logging.getLogger(__name__)


class ErrorIA(Exception):
    """La IA no pudo dar una respuesta usable. `disponible=False`: la API no respondió."""

    def __init__(self, mensaje: str, disponible: bool = True):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.disponible = disponible


class LimiteAlcanzado(ErrorIA):
    """La agencia llegó a su límite de gasto mensual de IA: no se llama a la API."""


@dataclass(frozen=True)
class Resultado:
    texto: str
    uso: UsoIA


def texto_de(respuesta) -> str:
    return "".join(b.text for b in respuesta.content if b.type == "text").strip()


def llamar(
    *,
    cliente: anthropic.Anthropic,
    db: Session,
    usuario: Usuario,
    funcion: str,
    modelo: str,
    **parametros,
) -> Resultado:
    """Llama a la API y devuelve el texto de la respuesta (para funciones de un solo paso)."""
    respuesta, uso = pedir(
        cliente=cliente, db=db, usuario=usuario, funcion=funcion, modelo=modelo, **parametros
    )
    texto = texto_de(respuesta)
    if not texto:
        raise ErrorIA("La IA devolvió una respuesta vacía. Intentá de nuevo")
    return Resultado(texto=texto, uso=uso)


def pedir(
    *,
    cliente: anthropic.Anthropic,
    db: Session,
    usuario: Usuario,
    funcion: str,
    modelo: str,
    **parametros,
) -> tuple[anthropic.types.Message, UsoIA]:
    """Llama a messages.create, registra el uso y devuelve la respuesta completa.

    El uso se registra aunque la respuesta no sirva (rechazo o corte por max_tokens):
    esos tokens también se cobran.
    """
    limite = limite_de(db, usuario.agencia_id)
    if gastado_en_el_mes(db, usuario.agencia_id) >= limite:
        log.warning("IA %s: agencia %s en su límite mensual", funcion, usuario.agencia_id)
        # La IA viene incluida en la cuota: a la agencia no se le muestra cuánto cuesta.
        raise LimiteAlcanzado(
            "Este mes ya se usó toda la IA incluida en tu plan. "
            f"Vuelve a estar disponible el {proximo_mes()}."
        )

    inicio = time.perf_counter()
    try:
        respuesta = cliente.messages.create(model=modelo, **parametros)
    except anthropic.APIConnectionError as error:
        log.warning("IA %s: sin conexión (%s)", funcion, error)
        raise ErrorIA("No se pudo conectar con el servicio de IA", disponible=False) from error
    except anthropic.RateLimitError as error:
        log.warning("IA %s: límite de uso alcanzado (%s)", funcion, error)
        raise ErrorIA(
            "El servicio de IA está saturado, probá en un rato", disponible=False
        ) from error
    except anthropic.APIStatusError as error:
        # Autenticación, modelo inexistente, pedido inválido o falla del servidor:
        # para el usuario es lo mismo; el detalle (sin contenido) queda en el log.
        log.error("IA %s: error %s de la API (%s)", funcion, error.status_code, error.request_id)
        raise ErrorIA("El servicio de IA no está disponible", disponible=False) from error
    except TypeError as error:
        # El SDK lanza TypeError si no encuentra credenciales (ni clave ni `ant auth login`).
        log.error("IA %s: el cliente no está configurado: %s", funcion, error)
        raise ErrorIA("El servicio de IA no está configurado", disponible=False) from error
    latencia_ms = int((time.perf_counter() - inicio) * 1000)

    u = respuesta.usage
    cache_escrito = u.cache_creation_input_tokens or 0
    cache_leido = u.cache_read_input_tokens or 0
    uso = UsoIA(
        agencia_id=usuario.agencia_id,
        usuario_id=usuario.id,
        funcion=funcion,
        modelo=modelo,
        input_tokens=u.input_tokens,
        output_tokens=u.output_tokens,
        cache_creation_input_tokens=cache_escrito,
        cache_read_input_tokens=cache_leido,
        costo_usd=costo_usd(modelo, u.input_tokens, u.output_tokens, cache_escrito, cache_leido),
        latencia_ms=latencia_ms,
        stop_reason=respuesta.stop_reason,
        request_id=getattr(respuesta, "_request_id", None),
    )
    db.add(uso)
    db.commit()

    if respuesta.stop_reason == "refusal":
        raise ErrorIA("La IA no quiso generar este texto. Revisá los datos e intentá de nuevo")
    if respuesta.stop_reason == "max_tokens":
        raise ErrorIA("La respuesta de la IA quedó cortada. Intentá de nuevo")
    return respuesta, uso
