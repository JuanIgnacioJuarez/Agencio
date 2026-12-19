"""PDF del presupuesto de venta: lo descarga el vendedor y se lo manda al cliente.

Diseño (elegido por Nacho sobre una referencia): banda negra arriba con el nombre de la
agencia y su logo a la izquierda; título con el número; cliente, fechas y quién atiende;
el vehículo con su foto de portada y su ficha; la forma de pago con el total; y al pie
un QR al presupuesto online y el contacto de la sucursal.

No se guarda: se arma en cada descarga, así nunca queda desactualizado ni queda un
archivo con datos del cliente en el bucket público (decisiones, paso 7).

Usa las fuentes base del PDF (Helvetica): no hay que incluir archivos de fuentes y cubren
el español. Lo que no entra en Latin-1 (comillas tipográficas, emojis) se reemplaza.
"""

import io
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

import segno
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from PIL import Image, ImageOps

from app.models.enums import EstadoPresupuesto, Moneda, TipoPago

# --- Datos ------------------------------------------------------------------------------


@dataclass
class LineaPago:
    tipo: TipoPago | None  # None: sin forma de pago cargada, solo el precio
    monto: Decimal
    moneda: Moneda
    detalle: str | None = None


@dataclass
class DatosPdf:
    """Todo lo que va en el PDF, ya resuelto (etiquetas, nombres, imágenes en bytes)."""

    agencia: str
    numero: int
    estado: EstadoPresupuesto  # vencido si un vigente pasó su fecha
    fecha_emision: date
    fecha_vencimiento: date
    cliente: str
    vendedor: str
    vehiculo: str  # marca y modelo
    version: str | None
    ficha: list[tuple[str, str]]  # (dato, valor): año, kilometraje, combustible...
    precio: Decimal
    moneda: Moneda
    saldo: Decimal
    pagos: list[LineaPago] = field(default_factory=list)
    cotizacion_usd: Decimal | None = None
    observaciones: str | None = None
    link: str | None = None  # presupuesto online, para el QR
    contacto: list[str] = field(default_factory=list)  # líneas del pie, ya armadas
    logo: bytes | None = None
    foto: bytes | None = None


# --- Formato ------------------------------------------------------------------------------

MESES = (
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"
).split()
NOMBRE_PAGO = {
    TipoPago.CONTADO: "Contado",
    TipoPago.TRANSFERENCIA: "Transferencia",
    TipoPago.FINANCIADO: "Financiación",
    TipoPago.PERMUTA: "Permuta",
    TipoPago.SENA: "Seña entregada",
}
SELLO = {
    EstadoPresupuesto.VENCIDO: "VENCIDO",
    EstadoPresupuesto.RECHAZADO: "RECHAZADO",
    EstadoPresupuesto.ACEPTADO: "ACEPTADO",
}
REEMPLAZOS = str.maketrans(
    {"“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "−": "-", "…": "...",
     "•": "·", " ": " "}
)  # fmt: skip


def fecha_larga(dia: date) -> str:
    return f"{dia.day} de {MESES[dia.month - 1]} de {dia.year}"


def plata(valor: Decimal, moneda: Moneda) -> str:
    """Como se escribe en Argentina: "USD 18.500,00" y "$ 25.000.000,00"."""
    texto = f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{'USD' if moneda == Moneda.USD else '$'} {texto}"


def latin1(texto: str) -> str:
    """Las fuentes base del PDF solo tienen Latin-1: lo demás se aproxima o se tapa."""
    texto = unicodedata.normalize("NFC", texto).translate(REEMPLAZOS)
    return "".join(_latin1(c) for c in texto).strip()


def _latin1(caracter: str) -> str:
    if ord(caracter) < 256:
        return caracter
    # "ő" → "o"; un emoji o un ideograma no tienen equivalente y se omiten.
    base = unicodedata.normalize("NFKD", caracter)[0]
    return base if ord(base) < 256 else ""


# --- Dibujo -------------------------------------------------------------------------------

NEGRO = (17, 17, 17)
GRIS = (110, 110, 110)
GRIS_CLARO = (205, 205, 205)
MARGEN = 18
ANCHO = 210
UTIL = ANCHO - 2 * MARGEN
ALTO_PIE = 44  # mm reservados abajo para el QR y el contacto
FOTO = (74, 50)  # mm: ancho y alto de la foto del vehículo


def _jpeg(datos: bytes, caja: tuple[float, float] | None = None) -> io.BytesIO:
    """Pasa a JPEG (el PDF no lee WebP). Con caja, recorta al centro para llenarla."""
    with Image.open(io.BytesIO(datos)) as imagen:
        imagen = imagen.convert("RGB")
        if caja:
            ancho = 900
            imagen = ImageOps.fit(imagen, (ancho, round(ancho * caja[1] / caja[0])))
        salida = io.BytesIO()
        imagen.save(salida, "JPEG", quality=85)
    salida.seek(0)
    return salida


def _png(datos: bytes) -> io.BytesIO:
    with Image.open(io.BytesIO(datos)) as imagen:  # el logo ya llega en PNG; por las dudas
        salida = io.BytesIO()
        imagen.convert("RGBA").save(salida, "PNG")
    salida.seek(0)
    return salida


class _Pdf(FPDF):
    def __init__(self, datos: DatosPdf):
        super().__init__(format="A4", unit="mm")
        self.datos = datos
        # Arriba, lo que ocupa la banda: si el cuerpo pasa a otra página, arranca abajo de ella.
        self.set_margins(MARGEN, 46, MARGEN)
        self.set_auto_page_break(True, margin=ALTO_PIE + 6)
        self.set_title(latin1(f"Presupuesto {datos.numero:04d} - {datos.agencia}"))
        self.set_author(latin1(datos.agencia))
        self.set_creator("Agencio")

    def texto(self, tamano: float, estilo: str = "", color=NEGRO, espaciado: float = 0) -> None:
        self.set_font("Helvetica", estilo, tamano)
        self.set_text_color(*color)
        self.set_char_spacing(espaciado)

    def escribir(self, ancho: float, alto: float, contenido: str, **opciones) -> None:
        self.cell(ancho, alto, latin1(contenido), new_x=XPos.LMARGIN, new_y=YPos.NEXT, **opciones)

    def raya(self, y: float, grosor: float = 0.3, x1: float = MARGEN, x2: float = ANCHO - MARGEN):
        self.set_draw_color(*NEGRO)
        self.set_line_width(grosor)
        self.line(x1, y, x2, y)

    # Encabezado: banda negra con el nombre y, a la izquierda, el logo o un damero.
    def header(self) -> None:
        arriba, alto, inicio = 16, 22, 96
        self.set_fill_color(*NEGRO)
        abajo = arriba + alto
        banda = [(inicio, arriba), (ANCHO, arriba), (ANCHO, abajo), (inicio - 8, abajo)]
        self.polygon(banda, style="F")
        self.texto(17, "B", (255, 255, 255), espaciado=2.2)
        self.set_xy(inicio, arriba)
        self.cell(ANCHO - inicio - 12, alto, latin1(self.datos.agencia.upper()), align="R")
        if self.datos.logo:
            self.image(_png(self.datos.logo), x=MARGEN, y=arriba - 2, w=62, h=alto + 4,
                       keep_aspect_ratio=True)  # fmt: skip
        else:
            self._damero(arriba, alto, inicio)

    def _damero(self, arriba: float, alto: float, inicio: float) -> None:
        # Bandera a cuadros que se funde con la banda; cada casillero es un paralelogramo.
        lado, inclinacion = alto / 3, 2.2
        for fila in range(3):
            y = arriba + fila * lado
            for columna in range(7):
                if (fila + columna) % 2:
                    continue
                x = inicio - 10 - (7 - columna) * lado - fila * inclinacion
                if x < MARGEN + 12 + (2 - fila) * 6:
                    continue
                self.polygon(
                    [(x + inclinacion, y), (x + lado + inclinacion, y), (x + lado, y + lado),
                     (x, y + lado)],
                    style="F",
                )  # fmt: skip

    # Pie: QR al presupuesto online y contacto de la sucursal, en todas las páginas.
    def footer(self) -> None:
        arriba = 297 - ALTO_PIE + 3
        self.raya(arriba - 4, 0.2)
        if self.datos.link:
            qr = io.BytesIO()
            segno.make(self.datos.link, error="m").save(qr, kind="png", scale=8, border=0)
            qr.seek(0)
            self.image(qr, x=MARGEN, y=arriba, w=26, h=26, link=self.datos.link)
            self.texto(7, color=GRIS)
            self.set_xy(MARGEN - 1, arriba + 27)
            self.cell(28, 4, "Ver online", align="C", link=self.datos.link)
        self.texto(8.5, color=NEGRO, espaciado=0.4)
        y = arriba + 1
        for linea in self.datos.contacto:
            self.set_xy(MARGEN + 40, y)
            self.cell(UTIL - 40, 5, latin1(linea), align="R")
            y += 5.2
        self.texto(7, color=GRIS)
        self.set_xy(MARGEN + 40, arriba + 30)
        aviso = (
            f"Precio válido hasta el {fecha_larga(self.datos.fecha_vencimiento)}, "
            "sujeto a disponibilidad del vehículo."
        )
        self.cell(UTIL - 40, 4, latin1(aviso), align="R")
        if self.pages_count > 1:
            self.set_xy(MARGEN, 297 - 10)
            self.cell(UTIL, 4, f"Página {self.page_no()} de {{nb}}", align="C")

    # --- Cuerpo -------------------------------------------------------------------------

    def titulo(self) -> None:
        d = self.datos
        self.set_y(47)
        self.texto(19, "B", espaciado=2.4)
        self.cell(0, 10, f"PRESUPUESTO N° {d.numero:04d}", new_x=XPos.END)
        if d.estado in SELLO:
            self.set_x(self.get_x() + 6)
            self.texto(9, "B", (255, 255, 255), espaciado=1.2)
            self.set_fill_color(*(GRIS if d.estado != EstadoPresupuesto.ACEPTADO else NEGRO))
            self.cell(self.get_string_width(SELLO[d.estado]) + 8, 7, SELLO[d.estado],
                      align="C", fill=True)  # fmt: skip
        self.ln(12)
        izquierda = [("Cliente", d.cliente), ("Te atiende", d.vendedor)]
        derecha = [
            ("Fecha", fecha_larga(d.fecha_emision)),
            ("Válido hasta", fecha_larga(d.fecha_vencimiento)),
        ]
        y = self.get_y()
        for columna, filas in ((MARGEN, izquierda), (MARGEN + UTIL / 2 + 6, derecha)):
            self.set_y(y)
            for dato, valor in filas:
                self.set_x(columna)
                self.texto(10.5, color=GRIS, espaciado=0.5)
                self.cell(self.get_string_width(latin1(dato)) + 3, 6.5, latin1(f"{dato}:"))
                self.texto(10.5, espaciado=0.5)
                self.cell(UTIL / 2 - 30, 6.5, latin1(valor), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_y(y + 15)

    def encabezado_tabla(self, izquierda: str, derecha: str) -> None:
        y = self.get_y()
        self.raya(y, 0.3)
        self.set_y(y + 2)
        self.texto(8.5, "B", espaciado=1.2)
        self.cell(UTIL / 2, 7, izquierda)
        self.cell(UTIL / 2, 7, derecha, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.raya(self.get_y(), 1.1)
        self.set_y(self.get_y() + 3.5)

    def vehiculo(self) -> None:
        d = self.datos
        self.encabezado_tabla("VEHÍCULO", "")
        y = self.get_y()
        texto_x = MARGEN + FOTO[0] + 8
        if d.foto:
            self.set_fill_color(*NEGRO)
            self.rect(MARGEN, y - 1.5, FOTO[0], 1.5, style="F")  # el filete de la referencia
            self.image(_jpeg(d.foto, FOTO), x=MARGEN, y=y, w=FOTO[0], h=FOTO[1])
        else:
            texto_x = MARGEN
        ancho = ANCHO - MARGEN - texto_x
        self.set_xy(texto_x, y)
        self.texto(14, "B", espaciado=0.6)
        self.multi_cell(ancho, 7, latin1(d.vehiculo), new_x=XPos.LEFT, new_y=YPos.NEXT)
        if d.version:
            self.texto(10, color=GRIS, espaciado=0.4)
            self.multi_cell(ancho, 5.5, latin1(d.version), new_x=XPos.LEFT, new_y=YPos.NEXT)
        self.set_y(self.get_y() + 3)
        for dato, valor in d.ficha:
            self.set_x(texto_x)
            self.texto(9.5, color=GRIS, espaciado=0.4)
            self.cell(32, 5.8, latin1(dato))
            self.texto(9.5, espaciado=0.4)
            self.cell(ancho - 32, 5.8, latin1(valor), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        fondo = y + FOTO[1] if d.foto else 0
        self.set_y(max(self.get_y(), fondo) + 6)

    def forma_de_pago(self) -> None:
        d = self.datos
        self.encabezado_tabla("FORMA DE PAGO", "IMPORTE")
        lineas = d.pagos or [LineaPago(TipoPago.CONTADO, d.precio, d.moneda, None)]
        if not d.pagos:
            lineas[0].tipo = None  # sin forma de pago cargada: solo el precio
        for i, linea in enumerate(lineas):
            if i:
                self.raya(self.get_y(), 0.2)
            self.set_y(self.get_y() + 1.5)
            y = self.get_y()
            nombre = NOMBRE_PAGO.get(linea.tipo, "Precio del vehículo")
            self.texto(10.5, espaciado=0.5)
            self.cell(UTIL * 0.65, 6.5, latin1(nombre))
            self.cell(UTIL * 0.35, 6.5, plata(linea.monto, linea.moneda), align="R",
                      new_x=XPos.LMARGIN, new_y=YPos.NEXT)  # fmt: skip
            if linea.detalle and linea.detalle.lower() not in nombre.lower():
                self.texto(8.5, color=GRIS, espaciado=0.3)
                self.multi_cell(UTIL * 0.65, 4.6, latin1(linea.detalle),
                                new_x=XPos.LMARGIN, new_y=YPos.NEXT)  # fmt: skip
            self.set_y(max(self.get_y(), y + 6.5) + 1.5)
        self.raya(self.get_y(), 0.3)
        self.totales()

    def totales(self) -> None:
        d = self.datos
        x = MARGEN + UTIL * 0.45
        ancho = UTIL * 0.55
        filas = [("PRECIO", plata(d.precio, d.moneda), False)]
        if d.saldo != d.precio:
            filas.append(("SALDO A PAGAR", plata(d.saldo, d.moneda), True))
        else:
            filas[0] = ("TOTAL", filas[0][1], True)
        self.set_y(self.get_y() + 3)
        for nombre, valor, destacado in filas:
            self.set_x(x)
            self.texto(11.5 if destacado else 10.5, "B", espaciado=1.4)
            self.cell(ancho / 2, 7.5, nombre)
            self.texto(11.5 if destacado else 10.5, "B", espaciado=0.5)
            self.cell(ancho / 2, 7.5, valor, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.raya(self.get_y() + 2, 1.1, x1=x)
        if d.cotizacion_usd:
            self.set_y(self.get_y() + 4)
            self.texto(8.5, color=GRIS, espaciado=0.3)
            self.escribir(UTIL, 5, f"Cotización del dólar: {plata(d.cotizacion_usd, Moneda.ARS)}")
        self.set_y(self.get_y() + 5)

    def observaciones(self) -> None:
        texto = (self.datos.observaciones or "").strip()
        if not texto:
            return
        self.texto(8.5, "B", espaciado=1.2)
        self.escribir(UTIL, 6, "OBSERVACIONES")
        self.texto(10, espaciado=0.3)
        self.multi_cell(UTIL, 5.4, latin1(texto), new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def generar(datos: DatosPdf) -> bytes:
    pdf = _Pdf(datos)
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.titulo()
    pdf.vehiculo()
    pdf.forma_de_pago()
    pdf.observaciones()
    return bytes(pdf.output())
