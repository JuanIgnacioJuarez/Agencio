"""Precio de cada llamada a la API de Claude, a partir de los tokens que informa la respuesta."""

from dataclasses import dataclass
from decimal import Decimal

MILLON = Decimal(1_000_000)


@dataclass(frozen=True)
class Precio:
    """USD por millón de tokens."""

    entrada: Decimal
    salida: Decimal
    # Leer de la caché cuesta 0,1x la entrada, salvo en los modelos que lo abaratan.
    lectura: Decimal | None = None

    @property
    def escritura_cache(self) -> Decimal:  # caché de 5 minutos: 1,25x la entrada
        return self.entrada * Decimal("1.25")

    @property
    def lectura_cache(self) -> Decimal:
        return self.lectura if self.lectura is not None else self.entrada * Decimal("0.1")


# Precios de la API de Anthropic consultados en diciembre de 2026. Confirmar en
# https://www.anthropic.com/pricing antes de fijar el precio de la suscripción.
# Haiku 5.5: precio para pedidos de hasta 100K tokens de entrada (los nuestros son chicos).
PRECIOS: dict[str, Precio] = {
    "claude-haiku-5-5": Precio(entrada=Decimal("0.10"), salida=Decimal("0.50")),
    # Sonnet 5.5: la lectura de caché sale USD 0,10 (0,05x), la mitad que en Sonnet 5.
    "claude-sonnet-5-5": Precio(
        entrada=Decimal("2.00"), salida=Decimal("10.00"), lectura=Decimal("0.10")
    ),
}


def costo_usd(
    modelo: str,
    input_tokens: int,
    output_tokens: int,
    cache_creation_input_tokens: int = 0,
    cache_read_input_tokens: int = 0,
) -> Decimal:
    precio = PRECIOS.get(modelo)
    if precio is None:
        raise ValueError(f"Falta el precio del modelo {modelo} en app/ia/costos.py")
    total = (
        input_tokens * precio.entrada
        + output_tokens * precio.salida
        + cache_creation_input_tokens * precio.escritura_cache
        + cache_read_input_tokens * precio.lectura_cache
    )
    return (total / MILLON).quantize(Decimal("0.000001"))
