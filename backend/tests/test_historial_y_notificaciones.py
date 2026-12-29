"""Traslados, cambios de precio, notificaciones al dueño y borrado real de vehículos."""

from decimal import Decimal

import pytest
from sqlalchemy import update

from app.core.formato import monto
from app.db.session import SessionLocal, fijar_agencia
from app.models import Vehiculo
from tests.conftest import Cuenta, json_vehiculo

# El almacenamiento en memoria de los tests de fotos (autouse en ese módulo).
from tests.test_fotos import (
    almacen,  # noqa: F401
    imagen,
    subir,
)


def alta(cliente, headers, cuenta: Cuenta, **cambios) -> dict:
    datos = json_vehiculo(cuenta.sucursal_id, **cambios)
    respuesta = cliente.post("/vehiculos", headers=headers, json=datos)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def editar(cliente, headers, vehiculo_id: str, **cambios) -> dict:
    respuesta = cliente.patch(f"/vehiculos/{vehiculo_id}", headers=headers, json=cambios)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def notificaciones(cliente, headers, **params) -> list[dict]:
    respuesta = cliente.get("/notificaciones", headers=headers, params=params)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def no_leidas(cliente, headers) -> list[dict]:
    return notificaciones(cliente, headers, solo_no_leidas=True)


def poner_estado(cliente, cuenta: Cuenta, vehiculo_id: str, estado: str) -> None:
    """Para estados que todavía no pone ninguna operación (señado, vendido)."""
    agencia_id = cliente.get("/auth/yo", headers=cuenta.headers).json()["agencia_id"]
    with SessionLocal() as s:
        fijar_agencia(s, agencia_id)
        s.execute(update(Vehiculo).where(Vehiculo.id == vehiculo_id).values(estado=estado))
        s.commit()


@pytest.fixture
def con_costo(cliente, cuenta_a) -> dict:
    """Vehículo del dueño con costo: no genera avisos."""
    return alta(cliente, cuenta_a.headers, cuenta_a, costo="15000", moneda_costo="USD")


@pytest.fixture
def norte(cliente, cuenta_a) -> str:
    respuesta = cliente.post(
        "/sucursales",
        headers=cuenta_a.headers,
        json={"nombre": "Norte", "direccion": "Las Heras 500"},
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()["id"]


# --- Traslados -------------------------------------------------------------------------


@pytest.mark.parametrize("quien", ["dueno", "vendedor"])
def test_traslado_entre_sucursales(cliente, cuenta_a, vendedor_a, con_costo, norte, quien):
    headers = cuenta_a.headers if quien == "dueno" else vendedor_a
    url = f"/vehiculos/{con_costo['id']}/traslados"

    respuesta = cliente.post(url, headers=headers, json={"sucursal_destino_id": norte})
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["sucursal_id"] == norte

    historial = cliente.get(url, headers=headers).json()
    assert len(historial) == 1
    assert historial[0]["sucursal_origen_id"] == cuenta_a.sucursal_id
    assert historial[0]["sucursal_destino_id"] == norte
    assert historial[0]["usuario_nombre"] == ("Dueño" if quien == "dueno" else "Vendedor")


def test_la_sucursal_no_se_cambia_editando(cliente, cuenta_a, con_costo, norte):
    respuesta = cliente.patch(
        f"/vehiculos/{con_costo['id']}", headers=cuenta_a.headers, json={"sucursal_id": norte}
    )
    # El campo se ignora: la sucursal solo cambia con un traslado, que queda registrado.
    assert respuesta.status_code == 200
    assert respuesta.json()["sucursal_id"] == cuenta_a.sucursal_id


def test_traslado_a_la_misma_sucursal(cliente, cuenta_a, con_costo):
    respuesta = cliente.post(
        f"/vehiculos/{con_costo['id']}/traslados",
        headers=cuenta_a.headers,
        json={"sucursal_destino_id": cuenta_a.sucursal_id},
    )
    assert respuesta.status_code == 422


def test_traslado_a_una_sucursal_de_otra_agencia(cliente, cuenta_a, cuenta_b, con_costo):
    respuesta = cliente.post(
        f"/vehiculos/{con_costo['id']}/traslados",
        headers=cuenta_a.headers,
        json={"sucursal_destino_id": cuenta_b.sucursal_id},
    )
    assert respuesta.status_code == 422
    assert (
        cliente.get(f"/vehiculos/{con_costo['id']}/traslados", headers=cuenta_a.headers).json()
        == []
    )


def test_no_se_traslada_un_vehiculo_de_otra_agencia(cliente, cuenta_a, cuenta_b, con_costo):
    sucursal_b = cuenta_b.sucursal_id
    respuesta = cliente.post(
        f"/vehiculos/{con_costo['id']}/traslados",
        headers=cuenta_b.headers,
        json={"sucursal_destino_id": sucursal_b},
    )
    assert respuesta.status_code == 404


@pytest.mark.parametrize(("estado", "codigo"), [("senado", 200), ("vendido", 409)])
def test_traslado_segun_el_estado(cliente, cuenta_a, con_costo, norte, estado, codigo):
    poner_estado(cliente, cuenta_a, con_costo["id"], estado)
    respuesta = cliente.post(
        f"/vehiculos/{con_costo['id']}/traslados",
        headers=cuenta_a.headers,
        json={"sucursal_destino_id": norte},
    )
    assert respuesta.status_code == codigo


def test_no_se_traslada_un_vehiculo_archivado(cliente, cuenta_a, con_costo, norte):
    cliente.delete(f"/vehiculos/{con_costo['id']}", headers=cuenta_a.headers)
    respuesta = cliente.post(
        f"/vehiculos/{con_costo['id']}/traslados",
        headers=cuenta_a.headers,
        json={"sucursal_destino_id": norte},
    )
    assert respuesta.status_code == 409


# --- Cambios de precio -----------------------------------------------------------------


def test_el_dueno_cambia_el_precio_sin_avisarse(cliente, cuenta_a, con_costo):
    editar(cliente, cuenta_a.headers, con_costo["id"], precio="17900", moneda_precio="USD")
    historial = cliente.get(f"/vehiculos/{con_costo['id']}/precios", headers=cuenta_a.headers)
    cambio = historial.json()[0]
    assert Decimal(cambio["precio_anterior"]) == Decimal("18500")
    assert Decimal(cambio["precio_nuevo"]) == Decimal("17900")
    assert cambio["usuario_nombre"] == "Dueño"
    assert no_leidas(cliente, cuenta_a.headers) == []


def test_el_vendedor_cambia_el_precio_y_se_avisa_al_dueno(cliente, cuenta_a, vendedor_a, con_costo):
    editar(cliente, vendedor_a, con_costo["id"], precio="17900", moneda_precio="USD")

    (aviso,) = no_leidas(cliente, cuenta_a.headers)
    assert aviso["tipo"] == "cambio_precio"
    assert aviso["vehiculo_id"] == con_costo["id"]
    assert aviso["mensaje"] == (
        "Vendedor cambió el precio del Toyota Corolla 2019: USD 18.500 → USD 17.900."
    )
    # El vendedor también ve el historial de precios (el precio es público).
    historial = cliente.get(f"/vehiculos/{con_costo['id']}/precios", headers=vendedor_a).json()
    assert historial[0]["usuario_nombre"] == "Vendedor"
    assert notificaciones(cliente, vendedor_a) == []


def test_cambiar_solo_la_moneda_queda_registrado(cliente, cuenta_a, con_costo):
    editar(cliente, cuenta_a.headers, con_costo["id"], moneda_precio="ARS")
    (cambio,) = cliente.get(
        f"/vehiculos/{con_costo['id']}/precios", headers=cuenta_a.headers
    ).json()
    assert (cambio["moneda_anterior"], cambio["moneda_nueva"]) == ("USD", "ARS")


def test_editar_sin_cambiar_el_precio_no_registra_nada(cliente, cuenta_a, vendedor_a, con_costo):
    editar(cliente, vendedor_a, con_costo["id"], kilometraje=81000, precio="18500.00")
    assert (
        cliente.get(f"/vehiculos/{con_costo['id']}/precios", headers=cuenta_a.headers).json() == []
    )
    assert no_leidas(cliente, cuenta_a.headers) == []


# --- Costo pendiente -------------------------------------------------------------------


def test_un_vendedor_carga_un_auto_y_el_dueno_recibe_el_aviso(cliente, cuenta_a, vendedor_a):
    auto = alta(cliente, vendedor_a, cuenta_a)
    (aviso,) = no_leidas(cliente, cuenta_a.headers)
    assert aviso["tipo"] == "costo_pendiente"
    assert aviso["vehiculo_id"] == auto["id"]
    assert aviso["mensaje"] == "Falta cargar el costo del Toyota Corolla 2019 (lo cargó Vendedor)."


def test_el_dueno_carga_sin_costo_y_tambien_recibe_el_aviso(cliente, cuenta_a):
    alta(cliente, cuenta_a.headers, cuenta_a)
    assert [a["tipo"] for a in no_leidas(cliente, cuenta_a.headers)] == ["costo_pendiente"]


def test_con_costo_o_en_consignacion_no_hay_aviso_de_costo(
    cliente, cuenta_a, vendedor_a, con_costo
):
    alta(cliente, vendedor_a, cuenta_a, origen="consignacion")
    # En consignación no falta el costo: falta el acuerdo (paso 5).
    assert [a["tipo"] for a in no_leidas(cliente, cuenta_a.headers)] == ["acuerdo_pendiente"]


def test_cargar_el_costo_resuelve_el_aviso(cliente, cuenta_a, vendedor_a):
    auto = alta(cliente, vendedor_a, cuenta_a)
    editar(cliente, vendedor_a, auto["id"], kilometraje=81000)  # no lo duplica
    assert len(no_leidas(cliente, cuenta_a.headers)) == 1

    editar(cliente, cuenta_a.headers, auto["id"], costo="15000", moneda_costo="USD")
    assert no_leidas(cliente, cuenta_a.headers) == []
    assert notificaciones(cliente, cuenta_a.headers)[0]["leida"] is True


def test_pasar_a_consignacion_o_archivar_resuelve_el_aviso(cliente, cuenta_a, vendedor_a):
    uno = alta(cliente, vendedor_a, cuenta_a)
    otro = alta(cliente, vendedor_a, cuenta_a)
    editar(cliente, cuenta_a.headers, uno["id"], origen="consignacion")
    cliente.delete(f"/vehiculos/{otro['id']}", headers=cuenta_a.headers)
    tipos = [a["tipo"] for a in no_leidas(cliente, cuenta_a.headers)]
    assert tipos == ["acuerdo_pendiente"]  # el de consignación, no el de costo


def test_sacar_el_costo_vuelve_a_avisar(cliente, cuenta_a, con_costo):
    editar(cliente, cuenta_a.headers, con_costo["id"], costo=None, moneda_costo=None)
    assert [a["tipo"] for a in no_leidas(cliente, cuenta_a.headers)] == ["costo_pendiente"]


def test_el_aviso_va_a_cada_dueno_activo_y_no_a_otra_agencia(
    cliente, cuenta_a, cuenta_b, vendedor_a
):
    alta(cliente, vendedor_a, cuenta_a)
    assert len(no_leidas(cliente, cuenta_a.headers)) == 1
    assert notificaciones(cliente, cuenta_b.headers) == []


# --- Endpoints de notificaciones -------------------------------------------------------


def test_marcar_leidas_y_resumen(cliente, cuenta_a, vendedor_a):
    for _ in range(3):
        alta(cliente, vendedor_a, cuenta_a)
    resumen = cliente.get("/notificaciones/resumen", headers=cuenta_a.headers).json()
    assert resumen == {"no_leidas": 3}

    primera = no_leidas(cliente, cuenta_a.headers)[0]["id"]
    url = f"/notificaciones/{primera}/leida"
    assert cliente.post(url, headers=cuenta_a.headers).status_code == 204
    assert cliente.get("/notificaciones/resumen", headers=cuenta_a.headers).json()["no_leidas"] == 2

    assert cliente.post("/notificaciones/leidas", headers=cuenta_a.headers).status_code == 204
    assert no_leidas(cliente, cuenta_a.headers) == []
    assert len(notificaciones(cliente, cuenta_a.headers)) == 3


def test_no_se_marca_la_notificacion_de_otro(cliente, cuenta_a, cuenta_b, vendedor_a):
    alta(cliente, vendedor_a, cuenta_a)
    aviso = no_leidas(cliente, cuenta_a.headers)[0]["id"]
    for ajeno in (vendedor_a, cuenta_b.headers):
        assert cliente.post(f"/notificaciones/{aviso}/leida", headers=ajeno).status_code == 404
    assert len(no_leidas(cliente, cuenta_a.headers)) == 1


def test_sin_sesion_no_hay_notificaciones(cliente):
    assert cliente.get("/notificaciones").status_code == 401


# --- Borrado real ----------------------------------------------------------------------


def test_el_dueno_borra_un_vehiculo_con_su_historial_y_fotos(
    cliente,
    cuenta_a,
    vendedor_a,
    norte,
    almacen,  # noqa: F811
):
    auto = alta(cliente, vendedor_a, cuenta_a)  # deja un aviso de costo pendiente
    editar(cliente, vendedor_a, auto["id"], precio="17000", moneda_precio="USD")
    cliente.post(
        f"/vehiculos/{auto['id']}/traslados",
        headers=vendedor_a,
        json={"sucursal_destino_id": norte},
    )
    assert subir(cliente, cuenta_a.headers, auto["id"], imagen()).status_code == 201
    assert len(almacen.archivos) == 4  # la foto, sus dos versiones chicas y la vista previa

    url = f"/vehiculos/{auto['id']}/definitivo"
    assert cliente.delete(url, headers=cuenta_a.headers).status_code == 204
    assert cliente.get(f"/vehiculos/{auto['id']}", headers=cuenta_a.headers).status_code == 404
    assert notificaciones(cliente, cuenta_a.headers) == []
    assert almacen.archivos == {}


def test_el_vendedor_no_borra(cliente, cuenta_a, vendedor_a, con_costo):
    url = f"/vehiculos/{con_costo['id']}/definitivo"
    assert cliente.delete(url, headers=vendedor_a).status_code == 403


def test_no_se_borra_un_vehiculo_de_otra_agencia(cliente, cuenta_a, cuenta_b, con_costo):
    url = f"/vehiculos/{con_costo['id']}/definitivo"
    assert cliente.delete(url, headers=cuenta_b.headers).status_code == 404


def test_no_se_borra_un_vehiculo_con_presupuestos(cliente, cuenta_a, con_costo):
    ana = cliente.post(
        "/clientes", headers=cuenta_a.headers, json={"nombre": "Ana", "apellido": "Pérez"}
    ).json()
    cliente.post(
        "/presupuestos",
        headers=cuenta_a.headers,
        json={"vehiculo_id": con_costo["id"], "cliente_id": ana["id"]},
    )
    url = f"/vehiculos/{con_costo['id']}/definitivo"
    respuesta = cliente.delete(url, headers=cuenta_a.headers)
    assert respuesta.status_code == 409
    assert "archivalo" in respuesta.json()["detail"]


# --- Formato ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("valor", "moneda", "texto"),
    [
        ("18500", "USD", "USD 18.500"),
        ("18500.00", "USD", "USD 18.500"),
        ("1234567.5", "ARS", "ARS 1.234.567,50"),
        ("0", "ARS", "ARS 0"),
    ],
)
def test_formato_de_montos(valor, moneda, texto):
    assert monto(Decimal(valor), moneda) == texto
