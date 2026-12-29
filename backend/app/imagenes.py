"""Validación y preparación de las fotos que sube la agencia.

Nunca se guarda el archivo tal como llega:
- Se abre con Pillow para comprobar que es una imagen de verdad (no importa la extensión
  ni el Content-Type que mande el navegador: los dos se pueden falsificar).
- Se gira según la orientación de la cámara y se achica a un tamaño razonable.
- Una foto se guarda además en dos anchos chicos: la grilla del catálogo no tiene por qué
  bajar la de pantalla completa para mostrarla en una tarjeta.
- Se vuelve a codificar como WebP sin metadatos. Las fotos de un celular traen EXIF con
  la ubicación GPS de donde se sacaron (por ejemplo, la casa de un consignante) y el
  modelo del teléfono: el catálogo es público y eso no puede quedar expuesto.
"""

import io
import warnings
from dataclasses import dataclass, field

from PIL import Image, ImageOps, UnidentifiedImageError

FORMATOS_ACEPTADOS = {"JPEG", "PNG", "WEBP"}
MAX_BYTES = 15 * 1024 * 1024  # una foto de celular pesa 2–8 MB
MAX_PIXELES = 60_000_000  # 60 MP: más que eso no es una foto, es un intento de agotar memoria
LADO_MAXIMO = 1920  # alcanza para verla en pantalla completa
# Tarjetas y miniaturas; el frontend elige (`frontend/src/ui/fotos.ts`: son los mismos).
ANCHOS_CHICOS = (480, 960)
# La que muestra WhatsApp al compartir el link: apaisada y en JPG, que lo lee cualquiera.
PREVIA_ANCHO, PREVIA_ALTO = 1200, 630
CALIDAD_WEBP = 82
TIPO = "image/webp"

# Pillow tiene su propia defensa contra bombas de descompresión, pero por encima de este
# valor solo advierte (y recién falla al doble). Se alinea con nuestro límite y, más
# abajo, la advertencia se convierte en error.
Image.MAX_IMAGE_PIXELS = MAX_PIXELES


class ImagenInvalida(ValueError):
    pass


@dataclass(frozen=True)
class Imagen:
    datos: bytes
    ancho: int
    alto: int
    chicas: dict[int, bytes] = field(default_factory=dict)  # por ancho; un logo no tiene
    previa: bytes | None = None  # para la vista previa del link; un logo no tiene


def _webp(imagen: Image.Image) -> bytes:
    salida = io.BytesIO()
    # Sin exif=...: el archivo nuevo no lleva ningún metadato del original.
    imagen.save(salida, "WEBP", quality=CALIDAD_WEBP, method=4)
    return salida.getvalue()


def _achicar(imagen: Image.Image, ancho: int) -> bytes:
    """Al ancho pedido. Una más angosta queda como está: el archivo existe siempre."""
    if imagen.width <= ancho:
        return _webp(imagen)
    alto = max(1, round(imagen.height * ancho / imagen.width))
    return _webp(imagen.resize((ancho, alto), Image.Resampling.LANCZOS))


def _previa(imagen: Image.Image) -> bytes:
    """Recortada al centro. Siempre de la misma medida: va declarada en la página."""
    salida = io.BytesIO()
    recorte = ImageOps.fit(imagen, (PREVIA_ANCHO, PREVIA_ALTO), Image.Resampling.LANCZOS)
    # WhatsApp descarta las fotos pesadas: con esta calidad queda en unos 100–250 KB.
    recorte.save(salida, "JPEG", quality=75, optimize=True, progressive=True)
    return salida.getvalue()


LADO_LOGO = 600  # en el PDF ocupa unos 3 cm, y en el panel menos
TIPO_LOGO = "image/png"


def preparar(datos: bytes, *, logo: bool = False) -> Imagen:
    """Valida y recodifica. Una foto va en WebP; un logo, en PNG con transparencia (se
    apoya sobre fondos de distintos colores y el PDF no lee WebP con canal alfa)."""
    if len(datos) > MAX_BYTES:
        raise ImagenInvalida(f"La foto pesa más de {MAX_BYTES // (1024 * 1024)} MB")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            original = Image.open(io.BytesIO(datos))
        with original:
            if original.format not in FORMATOS_ACEPTADOS:
                raise ImagenInvalida("Formato no admitido: subí la foto en JPG, PNG o WebP")
            # Se controla antes de decodificar: Image.open solo leyó el encabezado.
            if original.width * original.height > MAX_PIXELES:
                raise ImagenInvalida("La foto tiene demasiada resolución")
            imagen = ImageOps.exif_transpose(original)  # aplica la rotación de la cámara
            imagen = imagen.convert("RGBA" if logo else "RGB")
            lado = LADO_LOGO if logo else LADO_MAXIMO
            imagen.thumbnail((lado, lado), Image.Resampling.LANCZOS)
            chicas, previa = {}, None
            if logo:
                salida = io.BytesIO()
                imagen.save(salida, "PNG", optimize=True)
                final = salida.getvalue()
            else:
                final = _webp(imagen)
                chicas = {ancho: _achicar(imagen, ancho) for ancho in ANCHOS_CHICOS}
                previa = _previa(imagen)
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
    ) as error:
        raise ImagenInvalida("El archivo no es una imagen válida") from error
    return Imagen(datos=final, ancho=imagen.width, alto=imagen.height, chicas=chicas, previa=previa)
