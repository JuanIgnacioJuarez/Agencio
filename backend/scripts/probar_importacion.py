"""Prueba la importación de Excel con la API real de Claude (cuesta menos de un centavo de dólar).

    uv run python -m scripts.probar_importacion             # interpreta y muestra los aciertos
    uv run python -m scripts.probar_importacion --archivo   # solo guarda el Excel (gratis)

Usa una planilla inventada y desprolija a propósito: título arriba, columnas mezcladas,
abreviaturas, precios escritos de varias formas, un vendido y un total. Crea una agencia
de prueba en la base de desarrollo, sube el archivo por la API, compara cada dato con el
esperado, muestra el costo y borra la agencia.
"""

import io
import secrets
import sys
import uuid
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine, text

from app.core.config import get_settings
from app.main import app

EJEMPLO = Path("media") / "stock-de-ejemplo.xlsx"  # carpeta que no va a git

TITULOS = ["Nº", "UNIDAD", "MOD.", "KMS", "CAJA", "COLOR", "PRECIO", "TOMADO EN", "DOMINIO"]
TITULOS += ["TITULAR", "OBS."]


def _v(marca, modelo, anio, km, precio, moneda, **otros) -> dict:
    return {
        "marca": marca, "modelo": modelo, "anio": anio, "kilometraje": km,
        "precio": precio, "moneda_precio": moneda, "tipo_vehiculo": "auto",
    } | otros  # fmt: skip


# (lo que dice la planilla, lo que tiene que quedar). None: no es un vehículo a cargar.
FILAS: list[tuple[list, dict | None]] = [
    (["gol trend 1.6 trendline", 2015, "98.000", "manual", "gris", "$ 8.500.000", "$ 7.000.000",
      "AB123CD", "Juan Pérez", "único dueño"],
     _v("Volkswagen", "Gol Trend", 2015, 98000, 8500000, "ARS", transmision="manual",
        color="gris", costo=7000000, moneda_costo="ARS", patente="AB123CD")),
    (["VW AMAROK V6 HIGHLINE 4X4 TDI", 2021, 74000, "AT", "blanca", "u$s 42.000", "u$s 37.500",
      "AE 456 FG", "", ""],
     _v("Volkswagen", "Amarok", 2021, 74000, 42000, "USD", transmision="automatica",
        color="blanco", combustible="diesel", carroceria="camioneta", costo=37500,
        moneda_costo="USD", patente="AE456FG")),
    (["corolla xei", 2019, "80 mil", "aut", "gris plata", "USD 18500", "", "AD789HI", "", "service oficial"],
     _v("Toyota", "Corolla", 2019, 80000, 18500, "USD", transmision="automatica", costo=None,
        patente="AD789HI")),
    (["Peugeot 208 Feline 1.6 tiptronic", 2020, 61000, "", "rojo", "16.200 dolares", "", "AE111JK", "", "toma permuta"],
     _v("Peugeot", "208", 2020, 61000, 16200, "USD", transmision="automatica", color="rojo",
        recibe_permuta=True)),
    (["honda xr 250 tornado", 2022, 12000, "", "roja", "$4.200.000", "", "A123BCD", "", ""],
     _v("Honda", "XR 250 Tornado", 2022, 12000, 4200000, "ARS", tipo_vehiculo="moto",
        cilindrada=250, color="rojo", carroceria="enduro")),
    (["Fiat Cronos Drive 1.3 GNC", "2021", "45.000 km", "MT", "blanco", "11,5 millones", "", "AF222LM", "Ana Gómez", "consignación"],
     _v("Fiat", "Cronos", 2021, 45000, 11500000, None, transmision="manual", color="blanco",
        combustible="gnc", origen="consignacion", costo=None)),
    (["ranger limited 3.2 4x4 diesel", 2020, 101000, "at", "negra", "u$s 33.500", "u$s 29.000", "AE333NO", "", "VTV vencida, debe 2 patentes"],
     _v("Ford", "Ranger", 2020, 101000, 33500, "USD", transmision="automatica", color="negro",
        combustible="diesel", carroceria="camioneta", costo=29000)),
    (["Renault Sandero Stepway", 2018, "s/d", "manual", "", "consultar", "", "AC444PQ", "", ""],
     _v("Renault", "Sandero Stepway", 2018, None, None, None, transmision="manual", color=None)),
    (["Chevrolet Onix LTZ", 2017, 83000, "manual", "azul", "$ 10.800.000", "", "AB555RS", "", ""],
     _v("Chevrolet", "Onix", 2017, 83000, 10800000, "ARS", transmision="manual", color="azul")),
    (["jeep renegade longitude", 2019, 56000, "automatica", "naranja", "u$s 17.900", "u$s 15.000", "AD666TU", "", ""],
     _v("Jeep", "Renegade", 2019, 56000, 17900, "USD", transmision="automatica",
        color="naranja", carroceria="suv", costo=15000)),
    (["Ford Ka SE", 2016, 90000, "manual", "gris", "$ 7.900.000", "", "AA777VW", "", "VENDIDO 12/12"],
     _v("Ford", "Ka", 2016, 90000, 7900000, "ARS", estado="descartada")),
    (["Toyota Hilux SRX 0km", 2026, "0 km", "at", "gris oscuro", "u$s 58.000", "", "", "", ""],
     _v("Toyota", "Hilux", 2026, 0, 58000, "USD", transmision="automatica", color="gris",
        carroceria="camioneta", patente=None)),
    (["yamaha fz 25", 2021, "9.500", "", "negro mate", "u$s 3.100", "", "A987ZYX", "", ""],
     _v("Yamaha", "FZ 25", 2021, 9500, 3100, "USD", tipo_vehiculo="moto", color="negro")),
    (["Citroen C3 aircross shine", 2019, "70000", "aut", "bordó", "u$s 13.900", "", "AD888XY", "", ""],
     _v("Citroën", "C3 Aircross", 2019, 70000, 13900, "USD", transmision="automatica",
        color="bordo")),
    (["Nissan Kicks Advance CVT", 2022, 38000, "", "blanco", "u$s 21.500", "u$s 19.000", "AF999ZA", "", ""],
     _v("Nissan", "Kicks", 2022, 38000, 21500, "USD", transmision="automatica", color="blanco",
        costo=19000)),
    (["Gol trend 3p", 2012, 145000, "manual", "negro", "6.900.000", "", "LKJ123", "", ""],
     _v("Volkswagen", "Gol Trend", 2012, 145000, 6900000, None, transmision="manual",
        color="negro", patente="LKJ123")),
    (["TOTAL 16 UNIDADES", "", "", "", "", "", "", "", "", ""], None),
]  # fmt: skip


def libro() -> bytes:
    excel = Workbook()
    hoja = excel.active
    hoja.title = "Stock"
    hoja.append(["AUTOMOTORES EL SOL - STOCK DICIEMBRE"])
    hoja.append([])
    hoja.append(TITULOS)
    for numero, (celdas, _) in enumerate(FILAS, start=1):
        hoja.append([numero, *celdas])
    notas = excel.create_sheet("Notas")
    notas.append(["Llamar al gestor"])
    salida = io.BytesIO()
    excel.save(salida)
    return salida.getvalue()


def _igual(esperado, quedo) -> bool:
    if isinstance(esperado, int) and not isinstance(esperado, bool) and quedo is not None:
        return Decimal(str(quedo)) == esperado
    if isinstance(esperado, str) and isinstance(quedo, str):
        return quedo.lower() == esperado.lower()
    return quedo == esperado


def main() -> None:
    if "--archivo" in sys.argv:
        EJEMPLO.parent.mkdir(exist_ok=True)
        EJEMPLO.write_bytes(libro())
        print(f"Guardado en {EJEMPLO.resolve()}")
        return
    slug = f"prueba-importacion-{uuid.uuid4().hex[:6]}"
    dueno = create_engine(get_settings().migrations_database_url)
    with TestClient(app) as api:
        try:
            alta = api.post(
                "/auth/registro",
                json={
                    "agencia_nombre": "Prueba importación",
                    "slug": slug,
                    "agencia_email": f"{slug}@ejemplo.com",
                    "sucursal_nombre": "Centro",
                    "sucursal_direccion": "San Martín 1",
                    "dueno_nombre": "Prueba",
                    "dueno_email": f"{slug}@ejemplo.com",
                    "dueno_password": secrets.token_urlsafe(16),
                },
            )
            alta.raise_for_status()
            api.headers["Authorization"] = f"Bearer {alta.json()['access_token']}"
            sucursal = api.get("/sucursales").json()[0]["id"]
            subida = api.post(
                "/importaciones",
                data={"sucursal_id": sucursal},
                files={"archivo": ("stock.xlsx", libro())},
            )
            if not subida.is_success:
                sys.exit(f"No se pudo leer el archivo: {subida.json()['detail']}")
            ruta = f"/importaciones/{subida.json()['id']}"
            print("Columnas:")
            for c in subida.json()["columnas"]:
                print(f"  {c['titulo']:<12} → {c['campo']}")
            pendientes = subida.json()["pendientes"]
            while pendientes:
                avance = api.post(f"{ruta}/interpretar")
                if not avance.is_success:
                    sys.exit(f"Falló la interpretación: {avance.json()['detail']}")
                pendientes = avance.json()["pendientes"]
            _comparar({f["numero"]: f for f in api.get(ruta).json()["filas"]})
            uso = api.get("/uso-ia").json()
            print(
                f"IA: {uso['llamadas']} llamadas, {uso['input_tokens']} tokens de entrada y"
                f" {uso['output_tokens']} de salida, USD {uso['costo_usd']}"
            )
        finally:
            with dueno.begin() as conexion:
                conexion.execute(text("DELETE FROM agencia WHERE slug = :s"), {"s": slug})


def _comparar(filas: dict[int, dict]) -> None:
    bien = total = 0
    print("\nVehículos:")
    for numero, (celdas, esperado) in enumerate(FILAS, start=4):
        fila = filas.get(numero)
        if esperado is None:
            afuera = fila is None or fila["estado"] == "descartada"
            errores = [] if afuera else ["no se descartó"]
            total, bien = total + 1, bien + afuera
        elif fila is None:
            errores = ["no se leyó la fila"]
            total += len(esperado)
        else:
            quedo = fila["datos"] | {"estado": fila["estado"]}
            errores = [
                f"{campo}: esperaba {valor!r} y quedó {quedo[campo]!r}"
                for campo, valor in esperado.items()
                if not _igual(valor, quedo[campo])
            ]
            total, bien = total + len(esperado), bien + len(esperado) - len(errores)
        print(f"  {'✗' if errores else '✓'} {celdas[0]}")
        for error in errores:
            print(f"      {error}")
    print(f"\n{bien} de {total} datos correctos")


if __name__ == "__main__":
    main()
