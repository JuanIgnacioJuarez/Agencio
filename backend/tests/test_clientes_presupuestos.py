"""Clientes y presupuestos: permisos por rol y reglas del negocio."""

from datetime import date, timedelta

import pytest

from app.core import fechas
from tests.conftest import Cuenta, json_vehiculo


def alta_cliente(cliente, headers, **datos):
    cuerpo = {"nombre": "Ana", "apellido": "Pérez", "dni": "30.123.456", **datos}
    respuesta = cliente.post("/clientes", headers=headers, json=cuerpo)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


@pytest.fixture
def vehiculo(cliente, cuenta_a: Cuenta) -> dict:
    respuesta = cliente.post(
        "/vehiculos", headers=cuenta_a.headers, json=json_vehiculo(cuenta_a.sucursal_id)
    )
    assert respuesta.status_code == 201
    return respuesta.json()


# --- Clientes -----------------------------------------------------------------------


def test_el_dni_se_normaliza(cliente, cuenta_a):
    assert alta_cliente(cliente, cuenta_a.headers)["dni"] == "30123456"


def test_un_dni_invalido_se_rechaza(cliente, cuenta_a):
    respuesta = cliente.post(
        "/clientes", headers=cuenta_a.headers, json={"nombre": "A", "apellido": "B", "dni": "12"}
    )
    assert respuesta.status_code == 422


def test_el_vendedor_ve_solo_sus_clientes(cliente, cuenta_a, vendedor_a):
    del_dueno = alta_cliente(cliente, cuenta_a.headers, nombre="Del", apellido="Dueño", dni=None)
    propio = alta_cliente(cliente, vendedor_a, nombre="Propio", apellido="Vendedor", dni=None)

    ids = {c["id"] for c in cliente.get("/clientes", headers=vendedor_a).json()}
    assert ids == {propio["id"]}
    assert cliente.get(f"/clientes/{del_dueno['id']}", headers=vendedor_a).status_code == 404
    editar = cliente.patch(f"/clientes/{del_dueno['id']}", headers=vendedor_a, json={"notas": "x"})
    assert editar.status_code == 404

    todos = {c["id"] for c in cliente.get("/clientes", headers=cuenta_a.headers).json()}
    assert todos == {del_dueno["id"], propio["id"]}


def test_el_dueno_asigna_un_cliente_a_un_vendedor(cliente, cuenta_a, vendedor_a):
    del_dueno = alta_cliente(cliente, cuenta_a.headers, nombre="Del", apellido="Dueño", dni=None)
    id_vendedor = cliente.get("/auth/yo", headers=vendedor_a).json()["id"]

    respuesta = cliente.patch(
        f"/clientes/{del_dueno['id']}", headers=cuenta_a.headers, json={"usuario_id": id_vendedor}
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["usuario_id"] == id_vendedor
    # Ahora lo ve el vendedor.
    assert cliente.get(f"/clientes/{del_dueno['id']}", headers=vendedor_a).status_code == 200


def test_el_vendedor_no_reasigna_clientes(cliente, cuenta_a, vendedor_a):
    propio = alta_cliente(cliente, vendedor_a, nombre="Propio", apellido="Vendedor", dni=None)
    id_dueno = cliente.get("/auth/yo", headers=cuenta_a.headers).json()["id"]
    url = f"/clientes/{propio['id']}"
    assert cliente.patch(url, headers=vendedor_a, json={"usuario_id": id_dueno}).status_code == 403
    # Mandar el propio no cambia nada y no es un error.
    yo = cliente.get("/auth/yo", headers=vendedor_a).json()["id"]
    assert cliente.patch(url, headers=vendedor_a, json={"usuario_id": yo}).status_code == 200


def test_no_se_asigna_a_alguien_de_otra_agencia_ni_dado_de_baja(
    cliente, cuenta_a, cuenta_b, vendedor_a
):
    propio = alta_cliente(cliente, cuenta_a.headers, dni=None)
    url = f"/clientes/{propio['id']}"
    ajeno = cliente.get("/auth/yo", headers=cuenta_b.headers).json()["id"]
    assert (
        cliente.patch(url, headers=cuenta_a.headers, json={"usuario_id": ajeno}).status_code == 422
    )

    vendedor = cliente.get("/auth/yo", headers=vendedor_a).json()["id"]
    baja = cliente.patch(f"/usuarios/{vendedor}", headers=cuenta_a.headers, json={"activo": False})
    assert baja.status_code == 200
    respuesta = cliente.patch(url, headers=cuenta_a.headers, json={"usuario_id": vendedor})
    assert respuesta.status_code == 422
    nulo = cliente.patch(url, headers=cuenta_a.headers, json={"usuario_id": None})
    assert nulo.status_code == 422


def test_dni_repetido_en_la_agencia(cliente, cuenta_a, vendedor_a):
    alta_cliente(cliente, cuenta_a.headers)
    respuesta = cliente.post(
        "/clientes",
        headers=vendedor_a,
        json={"nombre": "Otra", "apellido": "Persona", "dni": "30123456"},
    )
    assert respuesta.status_code == 409
    assert "dueño" in respuesta.json()["detail"]


def test_el_mismo_dni_en_otra_agencia_no_choca(cliente, cuenta_a, cuenta_b):
    alta_cliente(cliente, cuenta_a.headers)
    alta_cliente(cliente, cuenta_b.headers)


@pytest.mark.parametrize("buscar", ["perez", "ana pér", "30.123.456", "3512"])
def test_busqueda_de_clientes(cliente, cuenta_a, buscar):
    ana = alta_cliente(cliente, cuenta_a.headers, telefono="3512345678")
    alta_cliente(cliente, cuenta_a.headers, nombre="Luis", apellido="Gómez", dni=None)
    encontrados = cliente.get("/clientes", headers=cuenta_a.headers, params={"buscar": buscar})
    assert [c["id"] for c in encontrados.json()] == [ana["id"]]


# --- Presupuestos -------------------------------------------------------------------


def test_presupuesto_con_el_precio_del_vehiculo(cliente, cuenta_a, vehiculo):
    ana = alta_cliente(cliente, cuenta_a.headers)
    respuesta = cliente.post(
        "/presupuestos",
        headers=cuenta_a.headers,
        json={"vehiculo_id": vehiculo["id"], "cliente_id": ana["id"], "validez_dias": 10},
    )
    assert respuesta.status_code == 201, respuesta.text
    p = respuesta.json()
    assert (p["precio"], p["moneda"], p["estado"]) == ("18500.00", "USD", "vigente")
    emision = date.fromisoformat(p["fecha_emision"])
    assert emision == fechas.hoy()
    assert date.fromisoformat(p["fecha_vencimiento"]) == emision + timedelta(days=10)
    assert len(p["token_publico"]) >= 40
    assert p["sucursal_id"] == vehiculo["sucursal_id"]


def test_precio_sin_moneda_se_rechaza(cliente, cuenta_a, vehiculo):
    ana = alta_cliente(cliente, cuenta_a.headers)
    respuesta = cliente.post(
        "/presupuestos",
        headers=cuenta_a.headers,
        json={"vehiculo_id": vehiculo["id"], "cliente_id": ana["id"], "precio": "100"},
    )
    assert respuesta.status_code == 422


def test_el_vendedor_no_presupuesta_a_clientes_ajenos(cliente, cuenta_a, vendedor_a, vehiculo):
    del_dueno = alta_cliente(cliente, cuenta_a.headers)
    respuesta = cliente.post(
        "/presupuestos",
        headers=vendedor_a,
        json={"vehiculo_id": vehiculo["id"], "cliente_id": del_dueno["id"]},
    )
    assert respuesta.status_code == 404


def test_el_vendedor_ve_solo_sus_presupuestos(cliente, cuenta_a, vendedor_a, vehiculo):
    propio = alta_cliente(cliente, vendedor_a, dni=None)
    del_dueno = alta_cliente(cliente, cuenta_a.headers, dni=None)
    cuerpo = {"vehiculo_id": vehiculo["id"]}
    mio = cliente.post(
        "/presupuestos", headers=vendedor_a, json={**cuerpo, "cliente_id": propio["id"]}
    )
    ajeno = cliente.post(
        "/presupuestos", headers=cuenta_a.headers, json={**cuerpo, "cliente_id": del_dueno["id"]}
    )
    assert cliente.get("/presupuestos", headers=vendedor_a).json() == [mio.json()]
    assert cliente.get(f"/presupuestos/{ajeno.json()['id']}", headers=vendedor_a).status_code == 404
    assert len(cliente.get("/presupuestos", headers=cuenta_a.headers).json()) == 2


def test_no_se_presupuesta_un_vehiculo_retirado(cliente, cuenta_a, vehiculo):
    ana = alta_cliente(cliente, cuenta_a.headers)
    cliente.delete(f"/vehiculos/{vehiculo['id']}", headers=cuenta_a.headers)
    respuesta = cliente.post(
        "/presupuestos",
        headers=cuenta_a.headers,
        json={"vehiculo_id": vehiculo["id"], "cliente_id": ana["id"]},
    )
    assert respuesta.status_code == 409


def test_un_presupuesto_vencido_se_muestra_vencido(cliente, cuenta_a, vehiculo, monkeypatch):
    ana = alta_cliente(cliente, cuenta_a.headers)
    p = cliente.post(
        "/presupuestos",
        headers=cuenta_a.headers,
        json={"vehiculo_id": vehiculo["id"], "cliente_id": ana["id"], "validez_dias": 3},
    ).json()
    vencimiento = date.fromisoformat(p["fecha_vencimiento"])
    monkeypatch.setattr("app.api.presupuestos.hoy", lambda: vencimiento)
    assert cliente.get(f"/presupuestos/{p['id']}", headers=cuenta_a.headers).json()["estado"] == (
        "vigente"
    )
    monkeypatch.setattr("app.api.presupuestos.hoy", lambda: vencimiento + timedelta(days=1))
    assert cliente.get(f"/presupuestos/{p['id']}", headers=cuenta_a.headers).json()["estado"] == (
        "vencido"
    )


def test_filtro_por_estado_con_los_vencidos(cliente, cuenta_a, vehiculo, monkeypatch):
    ana = alta_cliente(cliente, cuenta_a.headers)

    def presupuestar(dias):
        cuerpo = {"vehiculo_id": vehiculo["id"], "cliente_id": ana["id"], "validez_dias": dias}
        return cliente.post("/presupuestos", headers=cuenta_a.headers, json=cuerpo).json()

    corto, largo, rechazado = presupuestar(2), presupuestar(30), presupuestar(30)
    cliente.post(f"/presupuestos/{rechazado['id']}/rechazar", headers=cuenta_a.headers)
    pasado = date.fromisoformat(corto["fecha_vencimiento"]) + timedelta(days=1)
    monkeypatch.setattr("app.api.presupuestos.hoy", lambda: pasado)

    def ids(estado):
        r = cliente.get("/presupuestos", headers=cuenta_a.headers, params={"estado": estado})
        return {p["id"] for p in r.json()}

    assert ids("vencido") == {corto["id"]}
    assert ids("vigente") == {largo["id"]}
    assert ids("rechazado") == {rechazado["id"]}
    assert ids("aceptado") == set()


def test_el_presupuesto_trae_nombres_y_link(cliente, cuenta_a, vehiculo):
    ana = alta_cliente(cliente, cuenta_a.headers)
    cuerpo = {"vehiculo_id": vehiculo["id"], "cliente_id": ana["id"]}
    p = cliente.post("/presupuestos", headers=cuenta_a.headers, json=cuerpo).json()
    assert p["cliente_nombre"] == "Ana Pérez"
    assert p["vehiculo_nombre"] == f"{vehiculo['marca']} {vehiculo['modelo']} {vehiculo['anio']}"
    assert p["link"].endswith(f"/p/{p['token_publico']}")
    lista = cliente.get("/presupuestos", headers=cuenta_a.headers).json()
    assert lista[0]["cliente_nombre"] == "Ana Pérez"


def test_no_se_presupuesta_con_datos_de_otra_agencia(cliente, cuenta_a, cuenta_b, vehiculo):
    de_b = alta_cliente(cliente, cuenta_b.headers)
    respuesta = cliente.post(
        "/presupuestos",
        headers=cuenta_a.headers,
        json={"vehiculo_id": vehiculo["id"], "cliente_id": de_b["id"]},
    )
    assert respuesta.status_code == 404
