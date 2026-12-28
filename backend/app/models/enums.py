"""Valores permitidos de los campos (docs: "Valores de los campos").

En la base se guardan sin tildes ni espacios; el frontend muestra las etiquetas.
"""

from enum import StrEnum

from sqlalchemy import Enum as SAEnum


def pg_enum(enum_cls: type[StrEnum], nombre: str) -> SAEnum:
    """Tipo ENUM nativo de PostgreSQL que guarda el valor (no el nombre del miembro)."""
    return SAEnum(
        enum_cls,
        name=nombre,
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
    )


class EstadoSuscripcion(StrEnum):
    PRUEBA = "prueba"
    ACTIVA = "activa"
    EN_GRACIA = "en_gracia"
    SOLO_LECTURA = "solo_lectura"
    CANCELADA = "cancelada"


class Rol(StrEnum):
    DUENO = "dueno"
    VENDEDOR = "vendedor"


class Origen(StrEnum):
    COMPRA = "compra"
    PERMUTA = "permuta"
    CONSIGNACION = "consignacion"


class TipoVehiculo(StrEnum):
    AUTO = "auto"
    MOTO = "moto"


class Combustible(StrEnum):
    NAFTA = "nafta"
    DIESEL = "diesel"
    GNC = "gnc"
    HIBRIDO = "hibrido"
    ELECTRICO = "electrico"


class Transmision(StrEnum):
    MANUAL = "manual"
    AUTOMATICA = "automatica"


class Carroceria(StrEnum):
    # Autos
    COUPE = "coupe"
    SEDAN = "sedan"
    HATCHBACK = "hatchback"
    SUV = "suv"
    CAMIONETA = "camioneta"
    UTILITARIO = "utilitario"
    # Motos
    CALLE = "calle"
    SCOOTER = "scooter"
    ENDURO = "enduro"
    DEPORTIVA = "deportiva"
    CUSTOM = "custom"


CARROCERIAS_AUTO = (
    Carroceria.COUPE,
    Carroceria.SEDAN,
    Carroceria.HATCHBACK,
    Carroceria.SUV,
    Carroceria.CAMIONETA,
    Carroceria.UTILITARIO,
)
CARROCERIAS_MOTO = (
    Carroceria.CALLE,
    Carroceria.SCOOTER,
    Carroceria.ENDURO,
    Carroceria.DEPORTIVA,
    Carroceria.CUSTOM,
)


class Color(StrEnum):
    BLANCO = "blanco"
    NEGRO = "negro"
    GRIS = "gris"
    PLATA = "plata"
    ROJO = "rojo"
    AZUL = "azul"
    VERDE = "verde"
    BEIGE = "beige"
    MARRON = "marron"
    AMARILLO = "amarillo"
    NARANJA = "naranja"
    BORDO = "bordo"
    OTRO = "otro"


class Moneda(StrEnum):
    ARS = "ARS"
    USD = "USD"


class EstadoVehiculo(StrEnum):
    DISPONIBLE = "disponible"
    SENADO = "senado"
    VENDIDO = "vendido"
    EN_PREPARACION = "en_preparacion"
    RETIRADO = "retirado"


class EstadoPresupuesto(StrEnum):
    VIGENTE = "vigente"
    VENCIDO = "vencido"
    ACEPTADO = "aceptado"
    RECHAZADO = "rechazado"


class TipoNotificacion(StrEnum):
    COSTO_PENDIENTE = "costo_pendiente"
    CAMBIO_PRECIO = "cambio_precio"
    ACUERDO_PENDIENTE = "acuerdo_pendiente"
    PERMUTA_PENDIENTE = "permuta_pendiente"


class EstadoFilaImportacion(StrEnum):
    PENDIENTE = "pendiente"  # leída del archivo, falta interpretarla
    EN_REVISION = "en_revision"
    DESCARTADA = "descartada"  # no se carga (un total, uno vendido o lo sacó el dueño)
    IMPORTADA = "importada"


class EstadoSena(StrEnum):
    VIGENTE = "vigente"
    APLICADA = "aplicada"
    DEVUELTA = "devuelta"
    PERDIDA = "perdida"


class TipoPago(StrEnum):
    CONTADO = "contado"
    TRANSFERENCIA = "transferencia"
    FINANCIADO = "financiado"
    PERMUTA = "permuta"
    SENA = "sena"


class EstadoVenta(StrEnum):
    CONFIRMADA = "confirmada"
    ANULADA = "anulada"


class DestinoPermuta(StrEnum):
    AGENCIA = "agencia"
    CONSIGNANTE = "consignante"


class TipoAcuerdo(StrEnum):
    PORCENTAJE = "porcentaje"
    MONTO_FIJO = "monto_fijo"
    PRECIO_PACTADO = "precio_pactado"


class EstadoConsignacion(StrEnum):
    VIGENTE = "vigente"
    VENDIDA = "vendida"
    RETIRADA = "retirada"
