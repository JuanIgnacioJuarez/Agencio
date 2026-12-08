"""Prueba el asistente interno contra la API real de Claude (cuesta unos centavos de dólar).

    uv run python -m scripts.probar_asistente              # preguntas de la semana 3
    uv run python -m scripts.probar_asistente --semana5    # stock y textos de la agencia

Crea una agencia de prueba en la base de desarrollo con tres autos (dos con más de 90
días en stock) y una clienta, hace las dos preguntas del entregable de la semana 3 (o,
con --semana5, carga textos de la agencia y hace las de la semana 5) en una misma
conversación, muestra las respuestas, las herramientas usadas y el costo de
cada llamada, y borra la agencia al terminar (con --conservar la deja para mirarla).

El costo "sin caché" se calcula con los mismos tokens cobrados a precio completo: es lo
que habría costado esta misma conversación sin prompt caching (semana 4).
"""

import sys
import uuid
from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core.config import get_settings
from app.ia.costos import costo_usd
from app.main import app

# Semana 5: una consulta de stock (con permuta) y otra sobre los textos de la agencia.
PREGUNTAS_SEMANA_5 = [
    "¿Tenemos algún auto que acepte permuta por menos de USD 16.000?",
    "Un cliente pregunta si financiamos y en cuántas cuotas. ¿Qué le digo?",
]

TEXTOS = [
    ("Financiación", "Créditos prendarios de hasta 48 cuotas con el Banco Nación."),
    ("Garantía", "Todos los usados tienen 3 meses de garantía de motor y caja."),
    ("Horarios", "Lunes a viernes de 9 a 18 y sábados de 9 a 13."),
]

PREGUNTAS = [
    "¿Qué autos llevan más de 90 días en stock?",
    "Armale un presupuesto del que lleva más días a Ana Pérez, válido por 10 días.",
]

# Semana 3, sin caché (7/12/2026): 5 llamadas, 16.105 tokens de entrada y 649 de salida.
LINEA_DE_BASE = Decimal("0.0387")

AUTOS = [  # (marca, modelo, versión, año, km, precio USD, días en stock)
    ("Toyota", "Corolla", "XEI 1.8", 2019, 80000, "18500", 130),
    ("Volkswagen", "Gol Trend", "Highline", 2017, 95000, "9800", 95),
    ("Fiat", "Cronos", "Drive 1.3", 2022, 30000, "15500", 20),
]


def main() -> None:
    conservar = "--conservar" in sys.argv
    semana5 = "--semana5" in sys.argv
    slug = f"prueba-asistente-{uuid.uuid4().hex[:6]}"
    dueno = create_engine(get_settings().migrations_database_url)
    with TestClient(app) as api:
        registro = api.post(
            "/auth/registro",
            json={
                "agencia_nombre": "Agencia de prueba",
                "slug": slug,
                "agencia_email": f"{slug}@ejemplo.com",
                "sucursal_nombre": "Centro",
                "sucursal_direccion": "San Martín 1234",
                "dueno_nombre": "Dueño de prueba",
                "dueno_email": f"dueno@{slug}.com",
                "dueno_password": "clave-de-prueba",
            },
        )
        registro.raise_for_status()
        headers = {"Authorization": f"Bearer {registro.json()['access_token']}"}
        sucursal_id = api.get("/sucursales", headers=headers).json()[0]["id"]
        try:
            for marca, modelo, version, anio, km, precio, dias in AUTOS:
                vehiculo = api.post(
                    "/vehiculos",
                    headers=headers,
                    json={
                        "sucursal_id": sucursal_id,
                        "origen": "compra",
                        "tipo_vehiculo": "auto",
                        "marca": marca,
                        "modelo": modelo,
                        "version": version,
                        "anio": anio,
                        "kilometraje": km,
                        "combustible": "nafta",
                        "transmision": "manual",
                        "carroceria": "sedan",
                        "color": "gris",
                        "precio": precio,
                        "moneda_precio": "USD",
                        "costo": str(int(int(precio) * 0.8)),
                        "moneda_costo": "USD",
                        "recibe_permuta": semana5 and modelo == "Gol Trend",
                    },
                )
                vehiculo.raise_for_status()
                with dueno.begin() as conn:  # simula que entró hace `dias` días
                    conn.execute(
                        text("UPDATE vehiculo SET creado_en = now() - :d WHERE id = :id"),
                        {"d": timedelta(days=dias), "id": vehiculo.json()["id"]},
                    )
            api.post(
                "/clientes",
                headers=headers,
                json={"nombre": "Ana", "apellido": "Pérez", "dni": "30123456"},
            ).raise_for_status()

            conversacion_id = None
            if semana5:
                for titulo, contenido in TEXTOS:
                    api.post(
                        "/textos", headers=headers, json={"titulo": titulo, "contenido": contenido}
                    ).raise_for_status()

            for pregunta in PREGUNTAS_SEMANA_5 if semana5 else PREGUNTAS:
                print(f"\n> {pregunta}")
                cuerpo = {"mensaje": pregunta, "conversacion_id": conversacion_id}
                respuesta = api.post("/asistente", headers=headers, json=cuerpo)
                if respuesta.status_code != 200:
                    sys.exit(f"FALLA {respuesta.status_code}: {respuesta.json()['detail']}")
                datos = respuesta.json()
                conversacion_id = datos["conversacion_id"]
                for accion in datos["acciones"]:
                    estado = "ok" if accion["ok"] else "ERROR"
                    print(f"   [{accion['herramienta']}: {estado}]")
                print(datos["respuesta"])

            presupuestos = api.get("/presupuestos", headers=headers).json()
            print(f"\nPresupuestos guardados: {len(presupuestos)}")
            for p in presupuestos:
                print(f"   {p['moneda']} {p['precio']}, vence {p['fecha_vencimiento']}")

            informe(dueno, slug, linea_de_base=not semana5)
        finally:
            if conservar:
                print(f"\nAgencia conservada: {slug} (dueno@{slug}.com / clave-de-prueba)")
            else:
                with dueno.begin() as conn:
                    conn.execute(text("DELETE FROM agencia WHERE slug = :s"), {"s": slug})


def informe(dueno, slug: str, linea_de_base: bool) -> None:
    """Tokens y costo de cada llamada, leídos de uso_ia (como dueño de las tablas)."""
    with dueno.connect() as conn:
        filas = conn.execute(
            text(
                "SELECT u.funcion, u.modelo, u.input_tokens, u.cache_creation_input_tokens,"
                " u.cache_read_input_tokens, u.output_tokens, u.costo_usd FROM uso_ia u"
                " JOIN agencia a ON a.id = u.agencia_id WHERE a.slug = :s ORDER BY u.creado_en"
            ),
            {"s": slug},
        ).all()
    print("\n  #  función              entrada  escritos  leídos  salida   costo USD")
    totales = [0, 0, 0, 0]
    costo = sin_cache = Decimal(0)
    for i, (funcion, modelo, entrada, escritos, leidos, salida, c) in enumerate(filas, 1):
        print(f"{i:>3}  {funcion:<19}{entrada:>8}{escritos:>10}{leidos:>8}{salida:>8}   {c:.4f}")
        for j, valor in enumerate((entrada, escritos, leidos, salida)):
            totales[j] += valor
        costo += c
        sin_cache += costo_usd(modelo, entrada + escritos + leidos, salida)
    entrada, escritos, leidos, salida = totales
    print(f"     total              {entrada:>8}{escritos:>10}{leidos:>8}{salida:>8}   {costo:.4f}")
    print("\n(entrada = a precio completo · escritos/leídos = de la caché)")
    print(f"Costo de la conversación:        USD {costo:.4f}")
    if sin_cache:
        ahorro = 1 - costo / sin_cache
        print(f"Los mismos tokens sin caché:     USD {sin_cache:.4f}  (ahorro {ahorro:.0%})")
    if linea_de_base:  # solo comparable con las mismas preguntas
        print(f"Línea de base de la semana 3:    USD {LINEA_DE_BASE:.4f}  ", end="")
        print(f"(ahorro {1 - costo / LINEA_DE_BASE:.0%})")


if __name__ == "__main__":
    main()
