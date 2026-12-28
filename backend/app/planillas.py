"""Lee un Excel (.xlsx) o un CSV y lo deja como filas de texto.

Todo queda escrito como lo escribiría una persona en Argentina: un número con decimales
lleva coma ("18500,5"). Así hay una sola forma de leer montos, venga la celda como número
o como texto. Si el formato de la celda dice la moneda, se agrega adelante ("USD 18500").

Los números los lee siempre este código, nunca la IA: un precio no puede cambiar en el
camino.
"""

import csv
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from openpyxl import load_workbook

from app.models.enums import Moneda

MAX_BYTES = 5 * 1024 * 1024
MAX_DESCOMPRIMIDO = 100 * 1024 * 1024  # un xlsx es un zip: contra bombas de descompresión
MAX_FILAS = 500
MAX_COLUMNAS = 60
MAX_CELDA = 300
# Hay planillas con miles de filas vacías con formato: hasta acá se busca.
_FILAS_A_MIRAR = 5000

_ERRORES_DE_EXCEL = {"#N/A", "#REF!", "#VALUE!", "#DIV/0!", "#NAME?", "#NULL!", "#NUM!"}


class PlanillaInvalida(Exception):
    """El archivo no se puede leer. El mensaje es para el usuario."""


@dataclass(frozen=True)
class Fila:
    numero: int  # el que se ve en Excel, para que la persona la encuentre
    celdas: list[str]

    def celda(self, indice: int) -> str:
        return self.celdas[indice] if indice < len(self.celdas) else ""


@dataclass
class Planilla:
    filas: list[Fila]
    avisos: list[str] = field(default_factory=list)


def leer_planilla(datos: bytes) -> Planilla:
    if datos.startswith(b"\xd0\xcf\x11\xe0"):
        raise PlanillaInvalida(
            "Es un Excel viejo (.xls) o tiene contraseña. Guardalo como .xlsx, sin contraseña"
        )
    if datos.startswith(b"PK"):
        planilla = _leer_xlsx(datos)
    elif b"\x00" in datos[:4096] and not datos.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise PlanillaInvalida("El archivo no es un Excel (.xlsx) ni un CSV")
    else:
        planilla = Planilla(_leer_csv(datos))
    if not planilla.filas:
        raise PlanillaInvalida("El archivo no tiene datos")
    # Unas filas de más por los títulos y el encabezado.
    if len(planilla.filas) > MAX_FILAS + 20:
        raise PlanillaInvalida(f"El archivo tiene más de {MAX_FILAS} filas. Dividilo en partes")
    return planilla


def _fila(numero: int, celdas: list[str]) -> Fila | None:
    limpias = [" ".join(c.split())[:MAX_CELDA] for c in celdas[:MAX_COLUMNAS]]
    while limpias and not limpias[-1]:
        limpias.pop()
    return Fila(numero, limpias) if limpias else None


def _leer_xlsx(datos: bytes) -> Planilla:
    invalido = PlanillaInvalida("No se pudo abrir el Excel. Probá guardarlo de nuevo como .xlsx")
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as comprimido:
            if sum(i.file_size for i in comprimido.infolist()) > MAX_DESCOMPRIMIDO:
                raise PlanillaInvalida("El Excel es demasiado grande")
        libro = load_workbook(io.BytesIO(datos), read_only=True, data_only=True)
        hojas: list[tuple[str, list[Fila]]] = []
        for hoja in libro.worksheets:
            if hoja.sheet_state != "visible":
                continue
            # Algunos programas guardan mal el tamaño de la hoja y se leería una sola celda.
            hoja.reset_dimensions()
            filas = []
            for numero, celdas in enumerate(
                hoja.iter_rows(max_row=_FILAS_A_MIRAR, max_col=MAX_COLUMNAS), start=1
            ):
                if fila := _fila(numero, [_texto_de_celda(c) for c in celdas]):
                    filas.append(fila)
            if filas:
                hojas.append((hoja.title, filas))
    except PlanillaInvalida:
        raise
    except Exception as error:  # openpyxl lanza de todo con un archivo roto
        raise invalido from error
    if not hojas:
        return Planilla([])
    nombre, filas = max(hojas, key=lambda h: len(h[1]))
    otras = [n for n, _ in hojas if n != nombre]
    avisos = []
    if otras:
        avisos.append(
            f"Se leyó la hoja «{nombre}», que es la que más filas tiene. No se leyó: "
            + ", ".join(f"«{n}»" for n in otras)
        )
    return Planilla(filas, avisos)


def _texto_de_celda(celda) -> str:
    valor = celda.value
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "sí" if valor else "no"
    if isinstance(valor, datetime | date):
        return valor.isoformat()[:10]
    if isinstance(valor, int | float):
        # round: 18500.1 en binario es 18500.099999999999.
        numero = format(Decimal(str(round(valor, 4))).normalize(), "f").replace(".", ",")
        moneda = _moneda_del_formato(getattr(celda, "number_format", "") or "")
        return f"{moneda} {numero}" if moneda else numero
    texto = str(valor)
    return "" if texto.strip() in _ERRORES_DE_EXCEL else texto


def _moneda_del_formato(formato: str) -> str:
    """El "$" solo no alcanza: Excel lo pone por defecto en cualquier columna de plata."""
    return "USD" if re.search(r"U\$[SD]|US\$|USD", formato.replace('"', ""), re.I) else ""


def _leer_csv(datos: bytes) -> list[Fila]:
    if datos.startswith((b"\xff\xfe", b"\xfe\xff")):
        codificaciones = ["utf-16"]
    else:
        # El Excel en español guarda los CSV en Windows-1252.
        codificaciones = ["utf-8-sig", "cp1252", "latin-1"]
    for codificacion in codificaciones:
        try:
            texto = datos.decode(codificacion)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise PlanillaInvalida("No se pudo leer el CSV. Probá guardarlo como .xlsx")
    muestra = "\n".join(texto.splitlines()[:20])
    separador = max(";\t,", key=muestra.count)
    filas = []
    try:
        for numero, celdas in enumerate(csv.reader(io.StringIO(texto), delimiter=separador), 1):
            if numero > _FILAS_A_MIRAR:
                break
            if fila := _fila(numero, celdas):
                filas.append(fila)
    except csv.Error as error:
        raise PlanillaInvalida("No se pudo leer el CSV. Probá guardarlo como .xlsx") from error
    return filas


# --- Leer números escritos por personas -------------------------------------------------

_DOLARES = re.compile(r"U\$[SD]|US\$|USD|D[OÓ]LAR(ES)?|VERDES", re.I)
_PESOS = re.compile(r"\$|ARS|PESOS?", re.I)
_MULTIPLICADORES = [
    (re.compile(r"(MILLON(ES)?|MILLÓN|PALOS?)$", re.I), Decimal(1_000_000)),
    (re.compile(r"(MIL|K)$", re.I), Decimal(1000)),
]


def leer_moneda(texto: str) -> Moneda | None:
    if _DOLARES.search(texto):
        return Moneda.USD
    if _PESOS.search(texto):
        return Moneda.ARS
    return None


def leer_numero(texto: str) -> Decimal | None:
    """ "18.500" → 18500; "18.500,50" → 18500.50; "12 palos" → 12000000. None si no es claro."""
    limpio = _PESOS.sub("", _DOLARES.sub("", texto)).strip(" .-:")
    factor = Decimal(1)
    for patron, valor in _MULTIPLICADORES:
        if patron.search(limpio):
            limpio, factor = patron.sub("", limpio).strip(), valor
            break
    limpio = limpio.replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d{1,2})?", limpio):  # 18.500 o 18.500,50
        limpio = limpio.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d{1,2})?", limpio):  # 18,500 (Excel en inglés)
        limpio = limpio.replace(",", "")
    elif re.fullmatch(r"\d+(,\d{1,4})?", limpio):
        limpio = limpio.replace(",", ".")
    elif not re.fullmatch(r"\d+\.\d{1,2}", limpio):
        return None
    try:
        return Decimal(limpio) * factor
    except InvalidOperation:
        return None


def leer_kilometros(texto: str) -> int | None:
    if re.fullmatch(r"\s*(0|cero)\s*k(m|il[oó]metros?)?\.?\s*|\s*nuev[oa]\s*", texto, re.I):
        return 0
    numero = leer_numero(re.sub(r"k(m|il[oó]metros?|ms|mts)\.?\s*$", "", texto.strip(), flags=re.I))
    return int(numero) if numero is not None and numero <= 2_000_000 else None


def leer_anio(texto: str, este_anio: int) -> int | None:
    """ "2019", "mod. 2019", una fecha de 2019 o "19"."""
    if hallado := re.search(r"(?<!\d)(19|20)\d{2}(?!\d)", texto):
        return int(hallado.group())
    if hallado := re.fullmatch(r"\D*(\d{2})\D*", texto):
        corto = int(hallado.group(1))
        return 2000 + corto if 2000 + corto <= este_anio + 1 else 1900 + corto
    return None
