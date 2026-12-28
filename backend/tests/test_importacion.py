"""Importar el stock desde un Excel. La IA es falsa; los archivos son de verdad."""

import io
import json
from datetime import date, datetime
from decimal import Decimal

import pytest
from openpyxl import Workbook

from app.ia.importacion import (
    ESQUEMA_COLUMNAS,
    ESQUEMA_FILAS,
    LOTE,
    CampoColumna,
    CeldaOriginal,
    Columna,
    Columnas,
    FilaExtraida,
    completar,
    ordenar_columnas,
    parametros_columnas,
    parametros_filas,
)
from app.models.enums import Moneda
from app.planillas import (
    Fila,
    PlanillaInvalida,
    leer_anio,
    leer_kilometros,
    leer_moneda,
    leer_numero,
    leer_planilla,
)
from tests.ia_falsa import ClienteFalso, ClienteGuionado, texto, usando

TITULOS = ["Vehículo", "Año", "Km", "Precio U$S", "Costo", "Dominio", "Titular", "Estado"]
CAMPOS = ["vehiculo", "anio", "kilometraje", "precio", "costo", "patente", "ignorar", "estado"]


def excel(*filas, formato: str | None = None, otras: dict | None = None) -> bytes:
    libro = Workbook()
    for fila in filas:
        libro.active.append(fila)
    if formato:
        for columna in libro.active.iter_cols(min_row=2):
            for celda in columna:
                if isinstance(celda.value, int | float):
                    celda.number_format = formato
    for nombre, contenido in (otras or {}).items():
        hoja = libro.create_sheet(nombre)
        for fila in contenido:
            hoja.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def extraida(n: int, **cambios) -> dict:
    return {
        "n": n,
        "es_vehiculo": True,
        "tipo_vehiculo": "auto",
        "origen": None,
        "marca": "Volkswagen",
        "modelo": "Gol Trend",
        "version": "1.6",
        "anio": None,
        "kilometraje": None,
        "combustible": "nafta",
        "transmision": "manual",
        "carroceria": "hatchback",
        "cilindrada": None,
        "color": "gris",
        "color_detalle": "",
        "recibe_permuta": None,
        "precio_texto": "",
        "patente_texto": "",
    } | cambios


def columnas(campos=CAMPOS, fila_titulos=1, **cambios) -> str:
    return json.dumps(
        {
            "fila_titulos": fila_titulos,
            "columnas": [
                {"indice": i, "titulo": "lo que diga la IA", "campo": c}
                for i, c in enumerate(campos)
            ],
            "moneda_precio": "USD",
            "moneda_costo": "",
        }
        | cambios
    )


def guion(*respuestas) -> ClienteGuionado:
    """La primera, las columnas; las otras, una lista de filas por tanda."""
    return ClienteGuionado(
        *([texto(r if isinstance(r, str) else json.dumps({"filas": r}))] for r in respuestas)
    )


GOL = ["gol trend 1.6 nafta", 2015, "98.000 km", 8500, "u$s 7.000", "ab 123 cd", "Juan Pérez", ""]
CORSA = ["corsa classic", 2010, 150000, "5.200", "", "HGF222", "Ana Gómez", ""]
VENDIDO = ["ka", 2012, 90000, 6000, "", "KAA111", "", "VENDIDO"]


def subir(cliente, cuenta, contenido: bytes, nombre="stock.xlsx"):
    return cliente.post(
        "/importaciones",
        headers=cuenta.headers,
        data={"sucursal_id": cuenta.sucursal_id},
        files={"archivo": (nombre, contenido)},
    )


@pytest.fixture
def importada(cliente, cuenta_a) -> dict:
    """Tres filas: el Gol completo, el Corsa sin color ni transmisión y uno vendido."""
    ia = guion(
        columnas(),
        [
            extraida(2),
            extraida(3, marca="Chevrolet", modelo="Corsa", color=None, transmision=None),
            extraida(4, marca="Ford", modelo="Ka"),
        ],
    )
    with usando(ia):
        respuesta = subir(cliente, cuenta_a, excel(TITULOS, GOL, CORSA, VENDIDO))
        assert respuesta.status_code == 201, respuesta.text
        id_ = respuesta.json()["id"]
        avance = cliente.post(f"/importaciones/{id_}/interpretar", headers=cuenta_a.headers)
        assert avance.json() == {"total": 3, "pendientes": 0}
    return cliente.get(f"/importaciones/{id_}", headers=cuenta_a.headers).json()


def confirmar(cliente, cuenta, importacion, **datos):
    return cliente.post(
        f"/importaciones/{importacion['id']}/confirmar", headers=cuenta.headers, json=datos
    )


def cambiar(cliente, cuenta, importacion, numeros, **cambio):
    ids = [f["id"] for f in importacion["filas"] if f["numero"] in numeros]
    return cliente.patch(
        f"/importaciones/{importacion['id']}/filas",
        headers=cuenta.headers,
        json={"ids": ids} | cambio,
    )


def stock(cliente, cuenta) -> list[dict]:
    return cliente.get("/vehiculos", headers=cuenta.headers).json()


# --- Leer el archivo ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("escrito", "esperado"),
    [
        ("18500", "18500"),
        ("18.500", "18500"),
        ("$ 18.500.000", "18500000"),
        ("U$S 18.500,50", "18500.50"),
        ("18,500", "18500"),
        ("18500,5", "18500.5"),
        ("18500.50", "18500.50"),
        ("12 palos", "12000000"),
        ("12,5 millones", "12500000"),
        ("80 mil", "80000"),
        ("USD 9.900.-", "9900"),
        ("consultar", None),
        ("18.50.0", None),
        ("15000 o permuta", None),
        ("", None),
    ],
)
def test_leer_numeros_como_se_escriben_aca(escrito, esperado):
    assert leer_numero(escrito) == (None if esperado is None else Decimal(esperado))


def test_leer_monedas_kilometros_y_anios():
    assert leer_moneda("u$s 100") == leer_moneda("US$100") == leer_moneda("dólares") == "USD"
    assert leer_moneda("$ 100") == leer_moneda("pesos") == "ARS"
    assert leer_moneda("100") is None
    assert [leer_kilometros(t) for t in ("0 km", "0km", "80 mil km", "98.000", "s/d")] == [
        0, 0, 80000, 98000, None,
    ]  # fmt: skip
    anios = [leer_anio(t, 2026) for t in ("2019", "mod. 2019", "2019-01-01", "19", "98", "?")]
    assert anios == [2019, 2019, 2019, 2019, 1998, None]


def test_lee_celdas_de_todo_tipo():
    contenido = excel(
        ["Modelo", "Precio", "Fecha", "Ok", "Roto"],
        ["Gol   Trend\n1.6", 18500.1, datetime(2019, 1, 1), True, "#N/A"],
        [None, None, None],
        ["Corsa", 9000],
    )
    filas = leer_planilla(contenido).filas
    # Se conserva el número de fila de Excel, aunque haya vacías en el medio.
    assert [f.numero for f in filas] == [1, 2, 4]
    assert filas[1].celdas == ["Gol Trend 1.6", "18500,1", "2019-01-01", "sí"]


def test_la_moneda_puede_estar_en_el_formato_de_la_celda():
    filas = leer_planilla(excel(["Precio"], [18500], formato='"U$S" #,##0')).filas
    assert filas[1].celdas == ["USD 18500"]
    # El "$" lo pone Excel solo: no dice nada.
    assert leer_planilla(excel(["Precio"], [18500], formato='"$" #,##0')).filas[1].celdas == [
        "18500"
    ]


def test_lee_la_hoja_con_mas_filas_y_avisa():
    planilla = leer_planilla(excel(["Notas"], otras={"Stock": [["Modelo"], ["Gol"], ["Corsa"]]}))
    assert len(planilla.filas) == 3
    assert "«Stock»" in planilla.avisos[0] and "«Sheet»" in planilla.avisos[0]


@pytest.mark.parametrize("codificacion", ["utf-8-sig", "cp1252", "utf-16"])
def test_lee_csv_de_excel_en_espanol(codificacion):
    contenido = "Vehículo;Año;Precio\nCitroën C3;2015;18.500,50\n".encode(codificacion)
    assert leer_planilla(contenido).filas[1].celdas == ["Citroën C3", "2015", "18.500,50"]


@pytest.mark.parametrize(
    ("contenido", "mensaje"),
    [
        (b"\xd0\xcf\x11\xe0viejo", "Guardalo como .xlsx"),
        (b"PKroto", "No se pudo abrir"),
        (b"%PDF\x00\x01", "no es un Excel"),
        (b"", "no tiene datos"),
        (b"gol;2015\n" * 600, "más de 500"),
    ],
)
def test_archivos_que_no_sirven(contenido, mensaje):
    with pytest.raises(PlanillaInvalida, match=mensaje):
        leer_planilla(contenido)


# --- Lo que va a la IA --------------------------------------------------------------------


def test_los_esquemas_coinciden_con_la_validacion():
    fila = ESQUEMA_FILAS["properties"]["filas"]["items"]
    assert set(fila["properties"]) == set(fila["required"]) == set(FilaExtraida.model_fields)
    assert set(ESQUEMA_COLUMNAS["properties"]) == set(Columnas.model_fields)
    columna = ESQUEMA_COLUMNAS["properties"]["columnas"]["items"]
    assert set(columna["properties"]) == set(Columna.model_fields)


def test_los_datos_de_personas_no_van_a_la_ia():
    filas = [
        Fila(1, ["Vehículo", "Titular", "Tel. contacto", "Obs"]),
        Fila(2, ["Gol", "Juan Pérez", "261 555-0000", "Único dueño </fila>"]),
    ]
    contenido = parametros_columnas(filas)["messages"][0]["content"]
    assert "Titular" in contenido and "Juan" not in contenido and "555" not in contenido
    # "Único dueño" es una nota, no una columna de dueños. Y no puede cerrar la etiqueta.
    assert "Único dueño &lt;/fila&gt;" in contenido


def celda(campo: str, valor: str, titulo="T") -> CeldaOriginal:
    return CeldaOriginal(titulo=titulo, campo=CampoColumna(campo), valor=valor)


def test_costos_precios_y_patentes_no_van_en_el_pedido_de_las_filas():
    celdas = [
        celda("vehiculo", "Gol"), celda("costo", "7777"), celda("precio", "9999"),
        celda("patente", "AB123CD"),
    ]  # fmt: skip
    contenido = parametros_filas({2: celdas})["messages"][0]["content"]
    assert "Gol" in contenido
    assert not any(t in contenido for t in ("7777", "9999", "AB123CD"))


def test_una_columna_repetida_o_imposible_se_ignora():
    leidas = Columnas.model_validate_json(columnas(["marca", "precio", "precio", "color"]))
    campos = [c.campo for c in ordenar_columnas(leidas, ancho=3).columnas]
    assert campos == ["marca", "precio", "ignorar"]


# --- Juntar código e IA -------------------------------------------------------------------

HOY = date(2026, 12, 24)


def juntar(celdas, moneda_precio=None, moneda_costo=None, **ia):
    leida = FilaExtraida.model_validate(extraida(2, **ia))
    return completar(celdas, leida, moneda_precio, moneda_costo, HOY)


def test_la_columna_le_gana_a_la_ia():
    datos, _ = juntar([celda("anio", "2015"), celda("kilometraje", "98 mil")], anio=2020)
    assert (datos["anio"], datos["kilometraje"]) == (2015, 98000)


def test_un_precio_mezclado_en_el_texto_tiene_que_estar_escrito():
    celdas = [celda("vehiculo", "Gol Trend 2015 u$s 9.500 AB123CD")]
    datos, _ = juntar(celdas, precio_texto="U$S 9.500", patente_texto="AB 123 CD")
    assert (datos["precio"], datos["moneda_precio"]) == (Decimal("9500"), "USD")
    assert datos["patente"] == "AB123CD"
    inventado, _ = juntar(celdas, precio_texto="U$S 9.900", patente_texto="ZZ999ZZ")
    assert inventado["precio"] is None and inventado["patente"] is None


def test_la_moneda_sale_de_la_celda_o_del_titulo_y_no_se_adivina():
    assert juntar([celda("precio", "9500")])[0]["moneda_precio"] is None
    assert juntar([celda("precio", "9500")], Moneda.USD)[0]["moneda_precio"] == "USD"
    assert juntar([celda("precio", "$ 9500")], Moneda.USD)[0]["moneda_precio"] == "USD"
    assert juntar([celda("precio", "u$s 9500")], Moneda.ARS)[0]["moneda_precio"] == "USD"
    con_columna = [celda("precio", "9500"), celda("moneda_precio", "Dólares")]
    assert juntar(con_columna, Moneda.ARS)[0]["moneda_precio"] == "USD"


def test_lo_que_no_se_entiende_queda_vacio_y_se_avisa():
    datos, avisos = juntar(
        [celda("precio", "consultar"), celda("anio", "?"), celda("kilometraje", "muchos")]
    )
    assert datos["precio"] is datos["anio"] is datos["kilometraje"] is None
    assert len(avisos) == 3
    _, avisos = juntar([celda("precio", "u$s 18,5")])
    assert "muy bajo" in avisos[0]


def test_una_consignacion_no_lleva_costo():
    datos, avisos = juntar([celda("costo", "u$s 7000")], origen="consignacion")
    assert datos["costo"] is None and any("costo" in a for a in avisos)


# --- La importación completa --------------------------------------------------------------


def test_deja_todo_en_revision_sin_tocar_el_stock(cliente, cuenta_a, importada):
    gol, corsa, ka = importada["filas"]
    assert gol["lista"] and gol["datos"]["marca"] == "Volkswagen"
    assert (gol["datos"]["precio"], gol["datos"]["moneda_precio"]) == ("8500.00", "USD")
    assert (gol["datos"]["costo"], gol["datos"]["moneda_costo"]) == ("7000.00", "USD")
    assert (gol["datos"]["patente"], gol["datos"]["kilometraje"]) == ("AB123CD", 98000)
    assert not corsa["lista"] and corsa["faltan"] == ["transmision", "color"]
    assert ka["estado"] == "descartada" and "VENDIDO" in ka["avisos"][0]
    # Los títulos son los del archivo, y lo ignorado no se guarda.
    assert gol["original"][0]["titulo"] == "Vehículo"
    assert "Juan Pérez" not in json.dumps(importada)
    assert stock(cliente, cuenta_a) == []


def test_confirmar_carga_solo_las_listas_y_no_dos_veces(cliente, cuenta_a, importada):
    assert confirmar(cliente, cuenta_a, importada).json() == {"cargados": 1, "quedan": 1}
    assert confirmar(cliente, cuenta_a, importada).status_code == 409
    [gol] = stock(cliente, cuenta_a)
    assert (gol["modelo"], gol["estado"], gol["costo"]) == (
        "Gol Trend",
        "en_preparacion",
        "7000.00",
    )


def test_completar_varias_juntas_y_publicarlas(cliente, cuenta_a, importada):
    respuesta = cambiar(
        cliente, cuenta_a, importada, [2, 3], datos={"color": "rojo", "transmision": "manual"}
    )
    assert all(f["lista"] for f in respuesta.json()["filas"][:2])
    respuesta = confirmar(cliente, cuenta_a, importada, estado="disponible")
    assert respuesta.json() == {"cargados": 2, "quedan": 0}
    assert {v["estado"] for v in stock(cliente, cuenta_a)} == {"disponible"}
    # Un solo aviso por los costos que faltan, no uno por vehículo.
    avisos = cliente.get("/notificaciones", headers=cuenta_a.headers).json()
    assert len(avisos) == 1 and "costo de 1" in avisos[0]["mensaje"]
    # Terminada, no aparece más entre las que quedan por revisar.
    assert cliente.get("/importaciones", headers=cuenta_a.headers).json() == []


def test_descartar_y_recuperar(cliente, cuenta_a, importada):
    filas = cambiar(cliente, cuenta_a, importada, [2], descartar=True).json()["filas"]
    assert filas[0]["estado"] == "descartada" and not filas[0]["lista"]
    filas = cambiar(cliente, cuenta_a, importada, [2, 4], descartar=False).json()["filas"]
    assert [f["lista"] for f in filas] == [True, False, True]


def test_cambiar_a_moto_pide_carroceria_y_cilindrada(cliente, cuenta_a, importada):
    respuesta = cambiar(cliente, cuenta_a, importada, [2], datos={"tipo_vehiculo": "moto"})
    assert respuesta.json()["filas"][0]["faltan"] == ["carroceria", "cilindrada"]


def test_no_duplica_por_patente(cliente, cuenta_a, importada):
    juntas = cambiar(cliente, cuenta_a, importada, [2, 3], datos={"patente": "ab-123-cd"}).json()
    assert all("más de una fila" in f["repetida"] for f in juntas["filas"][:2])
    cambiar(cliente, cuenta_a, importada, [3], datos={"patente": None})
    assert confirmar(cliente, cuenta_a, importada).json()["cargados"] == 1
    # Ahora el Gol está en el stock: otra fila con su patente no se puede cargar.
    datos = {"patente": "AB123CD", "color": "rojo", "transmision": "manual"}
    corsa = cambiar(cliente, cuenta_a, importada, [3], datos=datos).json()["filas"][1]
    assert not corsa["lista"] and "en el stock" in corsa["repetida"]
    assert confirmar(cliente, cuenta_a, importada).status_code == 409


def test_una_fila_ya_cargada_no_se_cambia(cliente, cuenta_a, importada):
    confirmar(cliente, cuenta_a, importada)
    respuesta = cambiar(cliente, cuenta_a, importada, [2], datos={"color": "rojo"})
    assert respuesta.status_code == 409


def test_interpreta_de_a_tandas(cliente, cuenta_a):
    cantidad = LOTE + 2
    ia = guion(
        columnas(["vehiculo"]),
        [extraida(n) for n in range(2, 2 + LOTE)],
        # La IA se saltea la última: queda para completar a mano, no se pierde.
        [extraida(2 + LOTE)],
    )
    with usando(ia):
        contenido = excel(["Vehículo"], *([f"gol {i}"] for i in range(cantidad)))
        id_ = subir(cliente, cuenta_a, contenido).json()["id"]
        ruta = f"/importaciones/{id_}/interpretar"
        assert confirmar(cliente, cuenta_a, {"id": id_}).status_code == 409
        avances = [
            cliente.post(ruta, headers=cuenta_a.headers).json()["pendientes"] for _ in range(3)
        ]
    assert avances == [2, 0, 0]
    assert len(ia.pedidos) == 3  # sin pendientes no se llama a la IA
    ultima = cliente.get(f"/importaciones/{id_}", headers=cuenta_a.headers).json()["filas"][-1]
    assert ultima["estado"] == "en_revision" and "a mano" in ultima["avisos"][0]


def test_si_la_ia_falla_la_tanda_sigue_pendiente(cliente, cuenta_a):
    with usando(guion(columnas(["vehiculo"]))):
        id_ = subir(cliente, cuenta_a, excel(["Vehículo"], ["gol"])).json()["id"]
    with usando(ClienteFalso("no es json")):
        respuesta = cliente.post(f"/importaciones/{id_}/interpretar", headers=cuenta_a.headers)
    assert respuesta.status_code == 502
    [abierta] = cliente.get("/importaciones", headers=cuenta_a.headers).json()
    assert abierta["pendientes"] == 1


def test_un_total_se_descarta(cliente, cuenta_a):
    with usando(guion(columnas(["vehiculo"]), [extraida(2, es_vehiculo=False)])):
        id_ = subir(cliente, cuenta_a, excel(["Vehículo"], ["TOTAL 25 unidades"])).json()["id"]
        cliente.post(f"/importaciones/{id_}/interpretar", headers=cuenta_a.headers)
    [fila] = cliente.get(f"/importaciones/{id_}", headers=cuenta_a.headers).json()["filas"]
    assert fila["estado"] == "descartada"


def test_vendido_o_senado_en_las_notas(cliente, cuenta_a):
    notas = ["VENDIDO 12/12", "señado por Ana", "único dueño"]
    ia = guion(columnas(["vehiculo", "observaciones"]), [extraida(n) for n in (2, 3, 4)])
    with usando(ia):
        contenido = excel(["Vehículo", "Obs."], *(["gol", nota] for nota in notas))
        id_ = subir(cliente, cuenta_a, contenido).json()["id"]
        cliente.post(f"/importaciones/{id_}/interpretar", headers=cuenta_a.headers)
    filas = cliente.get(f"/importaciones/{id_}", headers=cuenta_a.headers).json()["filas"]
    assert [f["estado"] for f in filas] == ["descartada", "en_revision", "en_revision"]
    assert "registrá la seña" in filas[1]["avisos"][0] and filas[2]["avisos"] == []


def test_un_archivo_sin_vehiculos(cliente, cuenta_a):
    with usando(guion(columnas(["ignorar", "precio"]))):
        respuesta = subir(cliente, cuenta_a, excel(["Cliente", "Deuda"], ["Ana", 500]))
    assert respuesta.status_code == 422 and "stock" in respuesta.json()["detail"]


def test_borrar_la_revision_no_toca_el_stock(cliente, cuenta_a, importada):
    confirmar(cliente, cuenta_a, importada)
    ruta = f"/importaciones/{importada['id']}"
    assert cliente.delete(ruta, headers=cuenta_a.headers).status_code == 204
    assert cliente.get(ruta, headers=cuenta_a.headers).status_code == 404
    assert len(stock(cliente, cuenta_a)) == 1


# --- Permisos -----------------------------------------------------------------------------


def test_otra_agencia_no_la_ve_ni_la_toca(cliente, cuenta_a, cuenta_b, importada):
    ruta = f"/importaciones/{importada['id']}"
    assert cliente.get(ruta, headers=cuenta_b.headers).status_code == 404
    assert cliente.post(f"{ruta}/interpretar", headers=cuenta_b.headers).status_code == 404
    assert cambiar(cliente, cuenta_b, importada, [2], descartar=True).status_code == 404
    assert confirmar(cliente, cuenta_b, importada).status_code == 404
    assert cliente.delete(ruta, headers=cuenta_b.headers).status_code == 404
    assert cliente.get("/importaciones", headers=cuenta_b.headers).json() == []


def test_el_vendedor_no_importa(cliente, cuenta_a, vendedor_a, importada):
    ruta = f"/importaciones/{importada['id']}"
    assert cliente.get("/importaciones", headers=vendedor_a).status_code == 403
    assert cliente.get(ruta, headers=vendedor_a).status_code == 403
    assert cliente.post(f"{ruta}/confirmar", headers=vendedor_a, json={}).status_code == 403


def test_la_sucursal_tiene_que_ser_de_la_agencia(cliente, cuenta_a, cuenta_b, importada):
    datos = {"sucursal_id": cuenta_b.sucursal_id}
    assert cambiar(cliente, cuenta_a, importada, [2], datos=datos).status_code == 422
