"""Formato de datos para textos que lee una persona (por ejemplo, las notificaciones)."""

from decimal import Decimal


def monto(valor: Decimal, moneda: str) -> str:
    """Formato argentino: "USD 18.500" o "ARS 1.234.567,50" (sin decimales si son cero)."""
    entero = valor == valor.to_integral_value()
    texto = f"{valor:,.0f}" if entero else f"{valor:,.2f}"
    # Python usa la convención inglesa (1,234.50): se intercambian los separadores.
    texto = texto.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{moneda} {texto}"


# Los valores de los enums van sin tildes en la base (decisión 5d): esto es lo que lee una
# persona. Lo que no está acá se muestra tal cual.
ETIQUETAS = {
    "diesel": "diésel",
    "gnc": "GNC",
    "hibrido": "híbrido",
    "electrico": "eléctrico",
    "automatica": "automática",
    "coupe": "coupé",
    "sedan": "sedán",
    "suv": "SUV",
    "marron": "marrón",
    "bordo": "bordó",
}


def etiqueta(valor) -> str:
    texto = getattr(valor, "value", valor)
    return ETIQUETAS.get(texto, texto)
