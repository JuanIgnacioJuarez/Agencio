"""Cuentas con plata en dos monedas (docs, decisión 2).

Siempre Decimal, nunca float: 0.1 + 0.2 no da 0.3 en float, y con plata eso se nota.
La cotización es en pesos por dólar y la carga una persona; acá solo se aplica.
"""

from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

from app.models.enums import Moneda

CENTAVO = Decimal("0.01")


class FaltaCotizacion(ValueError):
    pass


def convertir(monto: Decimal, de: Moneda, a: Moneda, cotizacion_usd: Decimal | None) -> Decimal:
    """Pasa un monto de una moneda a otra, redondeado al centavo."""
    if de == a:
        return monto
    if cotizacion_usd is None:
        raise FaltaCotizacion("Hay montos en pesos y en dólares: cargá la cotización del dólar")
    convertido = monto * cotizacion_usd if de == Moneda.USD else monto / cotizacion_usd
    return convertido.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def total_en(
    montos: Iterable[tuple[Decimal, Moneda]], moneda: Moneda, cotizacion_usd: Decimal | None
) -> Decimal:
    return sum((convertir(monto, de, moneda, cotizacion_usd) for monto, de in montos), Decimal("0"))


def cubre(
    montos: list[tuple[Decimal, Moneda]],
    precio: Decimal,
    moneda: Moneda,
    cotizacion_usd: Decimal | None,
) -> bool:
    """Si las líneas suman el precio.

    Cada línea convertida se redondea al centavo, así que puede quedar medio centavo
    arriba o abajo: se acepta un centavo de diferencia por cada línea convertida.
    """
    convertidas = sum(1 for _, de in montos if de != moneda)
    diferencia = abs(total_en(montos, moneda, cotizacion_usd) - precio)
    return diferencia <= CENTAVO * convertidas
