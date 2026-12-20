"""CRUD de vehículos con los permisos de cada rol."""

import pytest

from tests.conftest import Cuenta, json_vehiculo


def crear(cliente, headers, **datos):
    return cliente.post("/vehiculos", headers=headers, json=datos)


@pytest.fixture
def vehiculo_con_costo(cliente, cuenta_a: Cuenta) -> dict:
    respuesta = crear(
        cliente,
        cuenta_a.headers,
        **json_vehiculo(cuenta_a.sucursal_id, costo="15000", moneda_costo="USD"),
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


# --- Costo: solo el dueño ------------------------------------------------------


def test_el_dueno_ve_el_costo(cliente, cuenta_a, vehiculo_con_costo):
    assert vehiculo_con_costo["costo"] == "15000.00"
    detalle = cliente.get(f"/vehiculos/{vehiculo_con_costo['id']}", headers=cuenta_a.headers)
    assert detalle.json()["costo"] == "15000.00"


def test_el_vendedor_nunca_recibe_el_costo(cliente, vendedor_a, vehiculo_con_costo):
    detalle = cliente.get(f"/vehiculos/{vehiculo_con_costo['id']}", headers=vendedor_a).json()
    listado = cliente.get("/vehiculos", headers=vendedor_a).json()
    assert detalle["precio"] == "18500.00"
    assert "costo" not in detalle and "moneda_costo" not in detalle
    assert len(listado) == 1
    assert "costo" not in listado[0] and "moneda_costo" not in listado[0]


def test_el_vendedor_no_puede_cargar_costo(cliente, cuenta_a, vendedor_a):
    respuesta = crear(
        cliente,
        vendedor_a,
        **json_vehiculo(cuenta_a.sucursal_id, costo="1000", moneda_costo="USD"),
    )
    assert respuesta.status_code == 403


def test_el_vendedor_carga_vehiculos_sin_costo(cliente, cuenta_a, vendedor_a):
    respuesta = crear(cliente, vendedor_a, **json_vehiculo(cuenta_a.sucursal_id))
    assert respuesta.status_code == 201
    assert "costo" not in respuesta.json()
    detalle = cliente.get(f"/vehiculos/{respuesta.json()['id']}", headers=cuenta_a.headers)
    assert detalle.json()["costo"] is None  # el dueño lo ve pendiente


def test_el_vendedor_no_puede_cambiar_el_costo(cliente, vendedor_a, vehiculo_con_costo):
    respuesta = cliente.patch(
        f"/vehiculos/{vehiculo_con_costo['id']}", headers=vendedor_a, json={"costo": "1"}
    )
    assert respuesta.status_code == 403


def test_el_vendedor_puede_cambiar_el_precio(cliente, vendedor_a, vehiculo_con_costo):
    respuesta = cliente.patch(
        f"/vehiculos/{vehiculo_con_costo['id']}", headers=vendedor_a, json={"precio": "19000"}
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["precio"] == "19000.00"


# --- Archivar: solo el dueño ---------------------------------------------------


def test_el_vendedor_no_puede_archivar(cliente, vendedor_a, vehiculo_con_costo):
    respuesta = cliente.delete(f"/vehiculos/{vehiculo_con_costo['id']}", headers=vendedor_a)
    assert respuesta.status_code == 403


def test_archivar_lo_saca_del_stock_pero_no_lo_borra(cliente, cuenta_a, vehiculo_con_costo):
    id_ = vehiculo_con_costo["id"]
    assert cliente.delete(f"/vehiculos/{id_}", headers=cuenta_a.headers).status_code == 204

    assert cliente.get("/vehiculos", headers=cuenta_a.headers).json() == []
    retirados = cliente.get("/vehiculos?estado=retirado", headers=cuenta_a.headers).json()
    assert [v["id"] for v in retirados] == [id_]

    editar = cliente.patch(f"/vehiculos/{id_}", headers=cuenta_a.headers, json={"precio": "1"})
    assert editar.status_code == 409


# --- Estados --------------------------------------------------------------------


def test_a_mano_solo_se_pone_disponible_o_en_preparacion(cliente, cuenta_a, vehiculo_con_costo):
    url = f"/vehiculos/{vehiculo_con_costo['id']}"
    ok = cliente.patch(url, headers=cuenta_a.headers, json={"estado": "en_preparacion"})
    assert ok.status_code == 200
    vendido = cliente.patch(url, headers=cuenta_a.headers, json={"estado": "vendido"})
    assert vendido.status_code == 422


# --- Reglas del vehículo ----------------------------------------------------------


@pytest.mark.parametrize(
    "cambios",
    [
        pytest.param({"tipo_vehiculo": "moto", "carroceria": "calle"}, id="moto-sin-cilindrada"),
        pytest.param({"carroceria": "enduro"}, id="auto-con-carroceria-de-moto"),
        pytest.param(
            {"origen": "consignacion", "costo": "100", "moneda_costo": "USD"},
            id="consignacion-con-costo",
        ),
        pytest.param({"costo": "100"}, id="costo-sin-moneda"),
        pytest.param({"anio": 1800}, id="anio-invalido"),
        pytest.param({"precio": "-1"}, id="precio-negativo"),
        pytest.param({"color": "fucsia"}, id="color-inexistente"),
    ],
)
def test_reglas_al_crear(cliente, cuenta_a, cambios):
    respuesta = crear(cliente, cuenta_a.headers, **json_vehiculo(cuenta_a.sucursal_id, **cambios))
    assert respuesta.status_code == 422


def test_moto_con_cilindrada(cliente, cuenta_a):
    datos = json_vehiculo(
        cuenta_a.sucursal_id,
        tipo_vehiculo="moto",
        carroceria="enduro",
        cilindrada=250,
        marca="Honda",
        modelo="XR",
    )
    assert crear(cliente, cuenta_a.headers, **datos).status_code == 201


def test_las_reglas_se_validan_tambien_al_editar(cliente, cuenta_a, vehiculo_con_costo):
    url = f"/vehiculos/{vehiculo_con_costo['id']}"
    # Pasar a moto sin cambiar carrocería ni cargar cilindrada.
    respuesta = cliente.patch(url, headers=cuenta_a.headers, json={"tipo_vehiculo": "moto"})
    assert respuesta.status_code == 422
    vacio = cliente.patch(url, headers=cuenta_a.headers, json={"marca": None})
    assert vacio.status_code == 422


def test_la_patente_se_normaliza(cliente, cuenta_a):
    datos = json_vehiculo(cuenta_a.sucursal_id, patente="ab 123-cd")
    assert crear(cliente, cuenta_a.headers, **datos).json()["patente"] == "AB123CD"


# --- Aislamiento por API ------------------------------------------------------------


def test_otra_agencia_no_ve_ni_toca_el_vehiculo(cliente, cuenta_b, vehiculo_con_costo):
    url = f"/vehiculos/{vehiculo_con_costo['id']}"
    assert cliente.get(url, headers=cuenta_b.headers).status_code == 404
    assert cliente.patch(url, headers=cuenta_b.headers, json={"precio": "1"}).status_code == 404
    assert cliente.delete(url, headers=cuenta_b.headers).status_code == 404
    assert cliente.get("/vehiculos", headers=cuenta_b.headers).json() == []


def test_no_se_puede_cargar_en_la_sucursal_de_otra_agencia(cliente, cuenta_a, cuenta_b):
    respuesta = crear(cliente, cuenta_a.headers, **json_vehiculo(cuenta_b.sucursal_id))
    assert respuesta.status_code == 422


# --- Listado ----------------------------------------------------------------------


def test_filtros_y_paginado(cliente, cuenta_a):
    crear(cliente, cuenta_a.headers, **json_vehiculo(cuenta_a.sucursal_id, marca="Ford"))
    crear(cliente, cuenta_a.headers, **json_vehiculo(cuenta_a.sucursal_id, marca="Toyota"))
    crear(cliente, cuenta_a.headers, **json_vehiculo(cuenta_a.sucursal_id, marca="Toyota"))

    toyotas = cliente.get("/vehiculos?marca=toyo", headers=cuenta_a.headers).json()
    assert len(toyotas) == 2
    pagina = cliente.get("/vehiculos?limite=2&desde=2", headers=cuenta_a.headers).json()
    assert len(pagina) == 1
    assert cliente.get("/vehiculos?limite=500", headers=cuenta_a.headers).status_code == 422


# --- Equipo: solo el dueño ------------------------------------------------------------


def test_el_vendedor_no_gestiona_equipo(cliente, cuenta_a, vendedor_a):
    assert cliente.get("/usuarios", headers=vendedor_a).status_code == 403
    sucursal = {"nombre": "Norte", "direccion": "Las Heras 1"}
    assert cliente.post("/sucursales", headers=vendedor_a, json=sucursal).status_code == 403
    # Pero sí ve las sucursales para cargar vehículos.
    assert cliente.get("/sucursales", headers=vendedor_a).status_code == 200


def test_vendedor_con_sucursal_de_otra_agencia(cliente, cuenta_a, cuenta_b):
    respuesta = cliente.post(
        "/usuarios",
        headers=cuenta_a.headers,
        json={
            "nombre": "X",
            "email": "x@ejemplo.com",
            "sucursal_id": cuenta_b.sucursal_id,
            "password_inicial": "clave-inicial",
        },
    )
    assert respuesta.status_code == 422


def test_buscar_por_modelo_patente_o_anio(cliente, cuenta_a):
    base = json_vehiculo(cuenta_a.sucursal_id)
    crear(
        cliente,
        cuenta_a.headers,
        **{
            **base,
            "marca": "Volkswagen",
            "modelo": "Gol Trend",
            "anio": 2015,
            "patente": "AB 123 CD",
        },
    )
    crear(
        cliente,
        cuenta_a.headers,
        **{**base, "marca": "Fiat", "modelo": "Cronos", "anio": 2021, "patente": "AE456FG"},
    )

    def modelos(texto):
        respuesta = cliente.get("/vehiculos", params={"buscar": texto}, headers=cuenta_a.headers)
        return sorted(v["modelo"] for v in respuesta.json())

    assert modelos("gol") == ["Gol Trend"]
    assert modelos("volks trend") == ["Gol Trend"]
    assert modelos("ab-123") == ["Gol Trend"]
    assert modelos("2021") == ["Cronos"]
    assert modelos("gol 2021") == []
    # Los comodines de LIKE se buscan como texto, no como comodines.
    assert modelos("%") == []
