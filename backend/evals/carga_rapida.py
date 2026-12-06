"""Tasa de acierto de la carga rápida sobre los casos de casos_carga_rapida.json.

Llama a la API real (gasta tokens: ~20 llamadas a Haiku, menos de un centavo de dólar):

    uv run python -m evals.carga_rapida            # todos los casos
    uv run python -m evals.carga_rapida gol-minimo # solo algunos, por id

Cómo se puntúa cada caso:
- Los campos de "esperado" tienen que coincidir.
- Los que no están en "esperado" ni en "ignorar" tienen que venir en null: así se mide
  también que el modelo no invente datos.
- "ignorar" son campos discutibles (por ejemplo, la carrocería de un modelo que existe
  en varias): no suman ni restan.
- otros_datos no se puntúa (es texto libre).
Los textos se comparan sin mayúsculas, tildes ni espacios de más.
"""

import json
import sys
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import anthropic

from app.core.config import get_settings
from app.ia.carga_rapida import Extraccion, interpretar, parametros, revisar
from app.ia.costos import costo_usd
from app.ia.llamada import ErrorIA

CARPETA = Path(__file__).parent
CASOS = CARPETA / "casos_carga_rapida.json"
CAMPOS = [c for c in Extraccion.model_fields if c != "otros_datos"]


def cargar_casos(ids: list[str] | None = None) -> list[dict]:
    casos = json.loads(CASOS.read_text())
    return [c for c in casos if not ids or c["id"] in ids]


def _normalizar(valor):
    if isinstance(valor, str):
        sin_tildes = unicodedata.normalize("NFKD", valor).encode("ascii", "ignore").decode()
        return " ".join(sin_tildes.lower().replace("-", " ").split()) or None  # "" = vacío
    if isinstance(valor, int | float | Decimal) and not isinstance(valor, bool):
        return Decimal(str(valor))
    return valor


@dataclass
class ResultadoCaso:
    id: str
    errores: dict[str, tuple] = field(default_factory=dict)  # campo: (esperado, obtenido)
    puntuados: int = 0
    falla: str | None = None  # la llamada o la validación fallaron

    @property
    def correcto(self) -> bool:
        return self.falla is None and not self.errores


def puntuar(caso: dict, obtenido: dict) -> ResultadoCaso:
    resultado = ResultadoCaso(caso["id"])
    for campo in CAMPOS:
        if campo in caso.get("ignorar", []):
            continue
        esperado = caso["esperado"].get(campo)
        resultado.puntuados += 1
        if _normalizar(esperado) != _normalizar(obtenido.get(campo)):
            resultado.errores[campo] = (esperado, obtenido.get(campo))
    return resultado


@dataclass
class Resumen:
    resultados: list[ResultadoCaso]
    input_tokens: int = 0
    output_tokens: int = 0
    costo: Decimal = Decimal(0)
    segundos: float = 0.0

    @property
    def casos_correctos(self) -> int:
        return sum(r.correcto for r in self.resultados)

    @property
    def campos_correctos(self) -> tuple[int, int]:
        total = sum(r.puntuados for r in self.resultados if r.falla is None)
        errores = sum(len(r.errores) for r in self.resultados if r.falla is None)
        return total - errores, total

    def errores_por_campo(self) -> dict[str, int]:
        cuenta: dict[str, int] = {}
        for r in self.resultados:
            for campo in r.errores:
                cuenta[campo] = cuenta.get(campo, 0) + 1
        return dict(sorted(cuenta.items(), key=lambda x: -x[1]))


def evaluar(cliente: anthropic.Anthropic, casos: list[dict], modelo: str) -> Resumen:
    resumen = Resumen(resultados=[])
    inicio = time.perf_counter()
    for caso in casos:
        try:
            respuesta = cliente.messages.create(model=modelo, **parametros(caso["texto"]))
        except anthropic.APIError as error:
            resumen.resultados.append(ResultadoCaso(caso["id"], falla=f"API: {error}"))
            continue
        u = respuesta.usage
        resumen.input_tokens += u.input_tokens
        resumen.output_tokens += u.output_tokens
        resumen.costo += costo_usd(modelo, u.input_tokens, u.output_tokens)
        texto = "".join(b.text for b in respuesta.content if b.type == "text")
        try:
            if respuesta.stop_reason != "end_turn":
                raise ErrorIA(f"stop_reason {respuesta.stop_reason}")
            campos = revisar(interpretar(texto)).campos
        except ErrorIA as error:
            resumen.resultados.append(ResultadoCaso(caso["id"], falla=error.mensaje))
            continue
        resumen.resultados.append(puntuar(caso, campos))
    resumen.segundos = time.perf_counter() - inicio
    return resumen


def _mostrar(valor) -> str:
    valor = getattr(valor, "value", valor)  # enums: solo el valor
    return "null" if valor is None else repr(valor if isinstance(valor, str) else str(valor))


def informe(resumen: Resumen, modelo: str) -> str:
    n = len(resumen.resultados)
    bien, total = resumen.campos_correctos
    lineas = [
        f"Carga rápida — {modelo} — {datetime.now():%Y-%m-%d %H:%M}",
        f"Casos correctos: {resumen.casos_correctos}/{n} ({resumen.casos_correctos / n:.0%})"
        if n
        else "Sin casos",
        f"Campos correctos: {bien}/{total} ({bien / total:.1%})" if total else "",
        f"Tokens: {resumen.input_tokens} entrada, {resumen.output_tokens} salida"
        f" — USD {resumen.costo:.4f} — {resumen.segundos:.1f} s",
        "",
    ]
    if errores := resumen.errores_por_campo():
        lineas.append("Errores por campo: " + ", ".join(f"{c} {k}" for c, k in errores.items()))
        lineas.append("")
    for r in resumen.resultados:
        if r.falla:
            lineas.append(f"✗ {r.id}: FALLA — {r.falla}")
        elif r.errores:
            detalle = "; ".join(
                f"{c}: esperado {_mostrar(e)}, vino {_mostrar(o)}"
                for c, (e, o) in r.errores.items()
            )
            lineas.append(f"✗ {r.id}: {detalle}")
        else:
            lineas.append(f"✓ {r.id}")
    return "\n".join(lineas)


def main() -> None:
    modelo = get_settings().modelo_carga_rapida
    clave = get_settings().anthropic_api_key or None
    casos = cargar_casos(sys.argv[1:] or None)
    try:
        cliente = anthropic.Anthropic(api_key=clave)
        cliente.models.retrieve(modelo)  # verifica credenciales y modelo antes de empezar
    except (TypeError, anthropic.AuthenticationError):
        sys.exit("Faltan credenciales: `ant auth login` o ANTHROPIC_API_KEY en backend/.env")
    resumen = evaluar(cliente, casos, modelo)
    texto = informe(resumen, modelo)
    print(texto)
    salida = CARPETA / "resultados" / f"carga_rapida-{datetime.now():%Y%m%d-%H%M}.txt"
    salida.parent.mkdir(exist_ok=True)
    salida.write_text(texto + "\n")
    print(f"\nGuardado en {salida.relative_to(CARPETA.parent)}")


if __name__ == "__main__":
    main()
