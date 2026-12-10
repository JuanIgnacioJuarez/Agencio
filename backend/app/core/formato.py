"""Formato de datos para textos que lee una persona (por ejemplo, las notificaciones)."""

from decimal import Decimal


def monto(valor: Decimal, moneda: str) -> str:
    """Formato argentino: "USD 18.500" o "ARS 1.234.567,50" (sin decimales si son cero)."""
    entero = valor == valor.to_integral_value()
    texto = f"{valor:,.0f}" if entero else f"{valor:,.2f}"
    # Python usa la convención inglesa (1,234.50): se intercambian los separadores.
    texto = texto.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{moneda} {texto}"
