"""Prueba el asistente interno contra la API real de Claude (cuesta unos centavos de dólar).

    uv run python -m scripts.probar_asistente

Crea una agencia de prueba en la base de desarrollo con tres autos (dos con más de 90
días en stock) y una clienta, hace las dos preguntas del entregable de la semana 3 en
una misma conversación, muestra las respuestas, las herramientas usadas y el costo, y
borra la agencia al terminar (con --conservar la deja para mirarla).
"""

import sys
import uuid
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core.config import get_settings
from app.main import app

PREGUNTAS = [
    "¿Qué autos llevan más de 90 días en stock?",
    "Armale un presupuesto del que lleva más días a Ana Pérez, válido por 10 días.",
]

AUTOS = [  # (marca, modelo, versión, año, km, precio USD, días en stock)
    ("Toyota", "Corolla", "XEI 1.8", 2019, 80000, "18500", 130),
    ("Volkswagen", "Gol Trend", "Highline", 2017, 95000, "9800", 95),
    ("Fiat", "Cronos", "Drive 1.3", 2022, 30000, "15500", 20),
]


def main() -> None:
    conservar = "--conservar" in sys.argv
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
            for pregunta in PREGUNTAS:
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

            uso = api.get("/uso-ia", headers=headers).json()
            print(
                f"\nLlamadas a la API: {uso['llamadas']} · tokens de entrada: "
                f"{uso['input_tokens']} · de salida: {uso['output_tokens']} · "
                f"costo: USD {float(uso['costo_usd']):.4f}"
            )
        finally:
            if conservar:
                print(f"\nAgencia conservada: {slug} (dueno@{slug}.com / clave-de-prueba)")
            else:
                with dueno.begin() as conn:
                    conn.execute(text("DELETE FROM agencia WHERE slug = :s"), {"s": slug})


if __name__ == "__main__":
    main()
