"""Servidor MCP: las mismas herramientas y permisos que el asistente, por MCP.

Con el cliente MCP en memoria del SDK: prueba el protocolo de punta a punta sin lanzar
un proceso aparte.
"""

import json

import pytest
from mcp import Client
from sqlalchemy import text

from app import servidor_mcp
from app.core.config import get_settings
from tests.conftest import json_vehiculo

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def como(monkeypatch):
    """Configura con qué usuario opera el servidor (lo que iría en backend/.env)."""

    def configurar(email: str, password: str):
        monkeypatch.setattr(get_settings(), "mcp_email", email)
        monkeypatch.setattr(get_settings(), "mcp_password", password)
        monkeypatch.setattr(servidor_mcp, "_identidad", None)

    return configurar


@pytest.fixture
def stock(cliente, cuenta_a, cuenta_b):
    datos = json_vehiculo(cuenta_a.sucursal_id, costo="15000", moneda_costo="USD")
    cliente.post("/vehiculos", headers=cuenta_a.headers, json=datos).raise_for_status()
    otra = json_vehiculo(cuenta_b.sucursal_id, marca="Honda", modelo="Wave", tipo_vehiculo="moto")
    otra["carroceria"] = "calle"
    otra["cilindrada"] = 110
    cliente.post("/vehiculos", headers=cuenta_b.headers, json=otra).raise_for_status()
    cliente.post(
        "/textos",
        headers=cuenta_a.headers,
        json={"titulo": "Garantía", "contenido": "3 meses de motor y caja"},
    ).raise_for_status()


async def usar(nombre: str, argumentos: dict):
    async with Client(servidor_mcp.servidor) as mcp:
        return await mcp.call_tool(nombre, argumentos)


async def test_lista_las_herramientas_del_asistente_con_sus_anotaciones():
    async with Client(servidor_mcp.servidor) as mcp:
        herramientas = {h.name: h for h in (await mcp.list_tools()).tools}
    assert set(herramientas) == {
        "buscar_vehiculos",
        "buscar_clientes",
        "buscar_info_agencia",
        "crear_cliente",
        "crear_presupuesto",
        "ver_ventas",
        "ver_metricas",
    }
    assert herramientas["ver_ventas"].annotations.read_only_hint is True
    assert herramientas["ver_metricas"].annotations.read_only_hint is True
    assert herramientas["buscar_vehiculos"].annotations.read_only_hint is True
    assert herramientas["crear_presupuesto"].annotations.read_only_hint is False


async def test_el_dueno_consulta_su_stock_y_nada_mas(stock, como):
    como("dueno@autos-maipu.com", "clave-del-dueno")
    resultado = await usar("buscar_vehiculos", {})
    assert not resultado.is_error
    datos = json.loads(resultado.content[0].text)
    assert [v["vehiculo"] for v in datos["vehiculos"]] == ["Toyota Corolla XEI 1.8"]
    assert datos["vehiculos"][0]["costo"] == 15000  # es el dueño


async def test_el_vendedor_no_ve_costos(stock, vendedor_a, como):
    como("vendedor@autos-maipu.com", "clave-propia")
    datos = json.loads((await usar("buscar_vehiculos", {})).content[0].text)
    assert "costo" not in datos["vehiculos"][0]


async def test_el_modelo_no_puede_elegir_la_agencia(stock, cuenta_b, como):
    como("dueno@autos-maipu.com", "clave-del-dueno")
    resultado = await usar("buscar_vehiculos", {"agencia_id": "cualquiera"})
    assert resultado.is_error
    assert "Datos inválidos" in resultado.content[0].text


async def test_sin_credenciales_validas_no_hace_nada(stock, como):
    como("dueno@autos-maipu.com", "otra-clave")
    resultado = await usar("buscar_vehiculos", {})
    assert resultado.is_error
    assert "incorrectos" in resultado.content[0].text

    como("", "")
    resultado = await usar("buscar_vehiculos", {})
    assert "MCP_EMAIL" in resultado.content[0].text


async def test_un_usuario_desactivado_deja_de_poder_usarlo(stock, vendedor_a, como, engine_dueno):
    como("vendedor@autos-maipu.com", "clave-propia")
    assert not (await usar("buscar_vehiculos", {})).is_error
    with engine_dueno.begin() as conn:
        conn.execute(text("UPDATE usuario SET activo = false WHERE email LIKE 'vendedor@%'"))
    resultado = await usar("buscar_vehiculos", {})
    assert resultado.is_error
    assert "ya no está activo" in resultado.content[0].text


async def test_los_textos_de_la_agencia_son_un_recurso(stock, como):
    como("dueno@autos-maipu.com", "clave-del-dueno")
    async with Client(servidor_mcp.servidor) as mcp:
        (recurso,) = (await mcp.list_resources()).resources
        assert str(recurso.uri) == servidor_mcp.URI_TEXTOS
        contenido = (await mcp.read_resource(servidor_mcp.URI_TEXTOS)).contents[0].text
    assert contenido == "## Garantía\n\n3 meses de motor y caja"
