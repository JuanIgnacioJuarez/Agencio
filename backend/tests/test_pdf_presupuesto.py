"""PDF del presupuesto, su número correlativo y los datos y el logo de la agencia."""

import io
import re
from datetime import date
from decimal import Decimal

import pytest
from PIL import Image

from app.api import presupuestos
from app.models.enums import EstadoPresupuesto, Moneda, TipoPago
from app.pdf_presupuesto import DatosPdf, LineaPago, generar, latin1, plata
from tests.test_fotos import AlmacenMemoria, almacen, imagen, subir  # noqa: F401
from tests.test_senas_y_presupuestos import alta_cliente, alta_vehiculo, presupuestar


def paginas(pdf: bytes) -> int:
    return len(re.findall(rb"/Type /Page\b(?!s)", pdf))


def presupuesto(cliente, cuenta, headers=None, **datos) -> dict:
    headers = headers or cuenta.headers
    auto = alta_vehiculo(cliente, cuenta)
    ana = alta_cliente(cliente, headers)
    respuesta = presupuestar(cliente, headers, auto["id"], ana["id"], **datos)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


@pytest.fixture
def capturar(monkeypatch) -> list[DatosPdf]:
    """Guarda lo que le llega al generador, para revisar los datos sin leer el PDF."""
    capturados: list[DatosPdf] = []

    def falso(datos: DatosPdf) -> bytes:
        capturados.append(datos)
        return b"%PDF-falso"

    monkeypatch.setattr(presupuestos, "generar", falso)
    return capturados


# --- Número ----------------------------------------------------------------------------


def test_el_numero_es_correlativo_por_agencia(cliente, cuenta_a, cuenta_b):
    assert presupuesto(cliente, cuenta_a)["numero"] == 1
    assert presupuesto(cliente, cuenta_a)["numero"] == 2
    assert presupuesto(cliente, cuenta_b)["numero"] == 1
    lista = cliente.get("/presupuestos", headers=cuenta_a.headers).json()
    assert sorted(p["numero"] for p in lista) == [1, 2]


# --- Descarga --------------------------------------------------------------------------


def test_descargar_el_pdf(cliente, cuenta_a):
    p = presupuesto(cliente, cuenta_a)
    respuesta = cliente.get(f"/presupuestos/{p['id']}/pdf", headers=cuenta_a.headers)
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == "application/pdf"
    assert respuesta.headers["content-disposition"] == (
        'attachment; filename="presupuesto-0001-autos-maipu.pdf"'
    )
    assert respuesta.content.startswith(b"%PDF")
    assert paginas(respuesta.content) == 1


def test_el_pdf_respeta_los_permisos(cliente, cuenta_a, cuenta_b, vendedor_a):
    del_dueno = presupuesto(cliente, cuenta_a)
    del_vendedor = presupuesto(cliente, cuenta_a, headers=vendedor_a)
    url = "/presupuestos/{}/pdf"
    assert cliente.get(url.format(del_vendedor["id"]), headers=vendedor_a).status_code == 200
    # El vendedor ve solo los suyos; otra agencia, ninguno. Ajeno: 404.
    assert cliente.get(url.format(del_dueno["id"]), headers=vendedor_a).status_code == 404
    assert cliente.get(url.format(del_dueno["id"]), headers=cuenta_b.headers).status_code == 404
    assert cliente.get(url.format(del_dueno["id"])).status_code == 401


def test_los_datos_del_pdf(cliente, cuenta_a, vendedor_a, capturar, almacen):  # noqa: F811
    h = cuenta_a.headers
    cliente.patch("/agencia", headers=h, json={"telefono": "261 555-1234", "whatsapp": None})
    sucursal = f"/sucursales/{cuenta_a.sucursal_id}"
    cliente.patch(sucursal, headers=h, json={"whatsapp": "261 555-9876"})
    auto = alta_vehiculo(
        cliente, cuenta_a, combustible="gnc", carroceria="suv", color="bordo", kilometraje=123456
    )
    subir(cliente, h, auto["id"])
    luis = alta_cliente(cliente, vendedor_a, "Luis")
    pagos = [
        {"tipo": "contado", "monto": "8500", "moneda": "USD"},
        {"tipo": "financiado", "monto": "10000", "moneda": "USD", "detalle": "12 cuotas"},
    ]
    p = presupuestar(
        cliente, vendedor_a, auto["id"], luis["id"], pagos=pagos, observaciones="Con service"
    ).json()
    assert cliente.get(f"/presupuestos/{p['id']}/pdf", headers=vendedor_a).status_code == 200

    [datos] = capturar
    assert (datos.agencia, datos.numero, datos.estado) == ("Agencia autos-maipu", 1, "vigente")
    assert (datos.cliente, datos.vendedor) == ("Luis Pérez", "Vendedor")
    assert (datos.vehiculo, datos.version) == ("Toyota Corolla", "XEI 1.8")
    assert datos.ficha == [
        ("Año", "2019"),
        ("Kilometraje", "123.456 km"),
        ("Combustible", "GNC"),
        ("Transmisión", "Automática"),
        ("Carrocería", "SUV"),
        ("Color", "Bordó"),
    ]
    assert (datos.precio, datos.saldo, datos.moneda) == (Decimal("18500"), Decimal("18500"), "USD")
    assert [(linea.tipo, linea.detalle) for linea in datos.pagos] == [
        ("contado", None),
        ("financiado", "12 cuotas"),
    ]
    assert datos.observaciones == "Con service"
    assert datos.link == f"http://localhost:5173/p/{p['token_publico']}"
    assert datos.contacto == [
        "localhost:5173/autos-maipu",
        "Sucursal Centro · San Martín 1234",
        # El teléfono es el de la agencia (la sucursal no tiene); el WhatsApp, el de la sucursal.
        "Tel. 261 555-1234 · WhatsApp 261 555-9876",
        "contacto@autos-maipu.com",
    ]
    assert datos.foto is not None and datos.logo is None  # la agencia todavía no tiene logo


def test_un_presupuesto_vencido_lo_dice(cliente, cuenta_a, capturar, engine_dueno):
    from sqlalchemy import text

    p = presupuesto(cliente, cuenta_a)
    with engine_dueno.begin() as conn:
        conn.execute(
            text("UPDATE presupuesto SET fecha_emision = fecha_emision - 30 WHERE id = :id"),
            {"id": p["id"]},
        )
    cliente.get(f"/presupuestos/{p['id']}/pdf", headers=cuenta_a.headers)
    assert capturar[0].estado == "vencido"


# --- Generador -------------------------------------------------------------------------


def _foto() -> bytes:
    salida = io.BytesIO()
    Image.new("RGB", (1600, 900), "steelblue").save(salida, "WEBP")
    return salida.getvalue()


def _logo() -> bytes:
    salida = io.BytesIO()
    Image.new("RGBA", (500, 200), (200, 80, 0, 128)).save(salida, "PNG")
    return salida.getvalue()


def datos_completos(**cambios) -> DatosPdf:
    datos = DatosPdf(
        agencia="Autos Maipú",
        numero=42,
        estado=EstadoPresupuesto.VIGENTE,
        fecha_emision=date(2026, 12, 14),
        fecha_vencimiento=date(2026, 12, 21),
        cliente="Ana Pérez",
        vendedor="Juan Gómez",
        vehiculo="Toyota Corolla",
        version="XEI “full” — CVT",
        ficha=[("Año", "2019"), ("Kilometraje", "80.000 km")],
        precio=Decimal("18500"),
        moneda=Moneda.USD,
        saldo=Decimal("17500"),
        pagos=[
            LineaPago(TipoPago.SENA, Decimal("1000"), Moneda.USD, "Seña"),
            LineaPago(TipoPago.PERMUTA, Decimal("7500000"), Moneda.ARS, "VW Gol 2015"),
            LineaPago(TipoPago.TRANSFERENCIA, Decimal("11500"), Moneda.USD),
        ],
        cotizacion_usd=Decimal("1250"),
        observaciones="Entrega en 48 horas 🚗",
        link="https://agencio.com.ar/p/abc",
        contacto=["agencio.com.ar/autos-maipu", "Sucursal Centro · San Martín 1234"],
        logo=_logo(),
        foto=_foto(),
    )
    for campo, valor in cambios.items():
        setattr(datos, campo, valor)
    return datos


def test_genera_una_pagina_con_todo():
    pdf = generar(datos_completos())
    assert pdf.startswith(b"%PDF") and paginas(pdf) == 1


@pytest.mark.parametrize(
    "cambios",
    [
        {"logo": None, "foto": None, "link": None, "pagos": [], "observaciones": None},
        {"estado": EstadoPresupuesto.VENCIDO, "cotizacion_usd": None, "version": None},
    ],
)
def test_genera_sin_los_datos_opcionales(cambios):
    assert generar(datos_completos(**cambios)).startswith(b"%PDF")


def test_un_texto_largo_pasa_a_otra_pagina():
    pdf = generar(datos_completos(observaciones="Condiciones de la operación. " * 120))
    assert paginas(pdf) == 2


def test_formatos():
    assert plata(Decimal("18500"), Moneda.USD) == "USD 18.500,00"
    assert plata(Decimal("25000000.5"), Moneda.ARS) == "$ 25.000.000,50"
    assert latin1("“Seña” — 100 % ½ ő 🚗") == '"Seña" - 100 % ½ o'


def test_dos_altas_a_la_vez_no_repiten_numero(cliente, cuenta_a, engine_dueno):
    """La segunda espera el candado de la primera y recién ahí calcula el máximo."""
    import threading

    from sqlalchemy import text

    p = presupuesto(cliente, cuenta_a)
    copia = text(
        "INSERT INTO presupuesto (agencia_id, sucursal_id, vehiculo_id, cliente_id, usuario_id,"
        " precio, moneda, validez_dias, fecha_emision, token_publico)"
        " SELECT agencia_id, sucursal_id, vehiculo_id, cliente_id, usuario_id, precio, moneda,"
        " validez_dias, fecha_emision, md5(random()::text) FROM presupuesto WHERE id = :id"
        " RETURNING numero"
    )
    numeros: list[int] = []
    primera = engine_dueno.connect()
    transaccion = primera.begin()
    numeros.append(primera.execute(copia, {"id": p["id"]}).scalar_one())

    def segunda():
        with engine_dueno.begin() as conn:
            numeros.append(conn.execute(copia, {"id": p["id"]}).scalar_one())

    hilo = threading.Thread(target=segunda)
    hilo.start()
    hilo.join(timeout=0.5)
    assert hilo.is_alive()  # esperando el candado de la primera
    transaccion.commit()
    primera.close()
    hilo.join(timeout=5)
    assert numeros == [2, 3]
