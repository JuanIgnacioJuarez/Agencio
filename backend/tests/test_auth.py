"""Alta de agencia, login, sesión y contraseña inicial de los vendedores."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import text

from app.core.config import get_settings
from app.core.security import crear_token
from tests.conftest import Cuenta, alta_agencia, login


def test_el_registro_crea_agencia_sucursal_y_dueno_logueado(cliente, cuenta_a: Cuenta):
    yo = cliente.get("/auth/yo", headers=cuenta_a.headers).json()
    assert yo["rol"] == "dueno"
    assert yo["email"] == "dueno@autos-maipu.com"
    assert yo["sucursal_id"] is None  # el dueño ve todas las sucursales


def test_no_se_puede_repetir_el_slug(cliente, cuenta_a):
    respuesta = cliente.post(
        "/auth/registro",
        json={
            "agencia_nombre": "Otra",
            "slug": "autos-maipu",
            "agencia_email": "otra@ejemplo.com",
            "sucursal_nombre": "Centro",
            "sucursal_direccion": "x 1",
            "dueno_nombre": "Otro",
            "dueno_email": "otro@ejemplo.com",
            "dueno_password": "clave-del-otro",
        },
    )
    assert respuesta.status_code == 409
    assert "URL" in respuesta.json()["detail"]


def test_no_se_puede_repetir_el_email_entre_agencias(cliente, cuenta_a):
    respuesta = cliente.post(
        "/auth/registro",
        json={
            "agencia_nombre": "Otra",
            "slug": "otra",
            "agencia_email": "otra@ejemplo.com",
            "sucursal_nombre": "Centro",
            "sucursal_direccion": "x 1",
            "dueno_nombre": "Otro",
            "dueno_email": "DUENO@autos-maipu.com",
            "dueno_password": "clave-del-otro",
        },
    )
    assert respuesta.status_code == 409


def test_slug_invalido(cliente):
    respuesta = cliente.post("/auth/registro", json={"slug": "Autos Maipú"})
    assert respuesta.status_code == 422


def test_login_correcto_sin_importar_mayusculas(cliente, cuenta_a):
    headers = login(cliente, "Dueno@Autos-Maipu.com", "clave-del-dueno")
    assert cliente.get("/auth/yo", headers=headers).status_code == 200


def test_login_incorrecto_no_revela_si_el_email_existe(cliente, cuenta_a):
    clave_mala = cliente.post(
        "/auth/login", json={"email": "dueno@autos-maipu.com", "password": "otra-clave"}
    )
    email_inexistente = cliente.post(
        "/auth/login", json={"email": "nadie@ejemplo.com", "password": "otra-clave"}
    )
    assert clave_mala.status_code == email_inexistente.status_code == 401
    assert clave_mala.json() == email_inexistente.json()


def test_sin_token_o_con_token_invalido_no_hay_acceso(cliente, cuenta_a):
    assert cliente.get("/vehiculos").status_code == 401
    malo = {"Authorization": "Bearer no-es-un-token"}
    assert cliente.get("/vehiculos", headers=malo).status_code == 401


def test_token_firmado_con_otra_clave_no_sirve(cliente, cuenta_a):
    yo = cliente.get("/auth/yo", headers=cuenta_a.headers).json()
    falso = jwt.encode(
        {
            "sub": yo["id"],
            "agencia_id": yo["agencia_id"],
            "exp": datetime.now(UTC) + timedelta(hours=1),
        },
        "otra-clave-de-32-bytes-o-mas-para-hmac",
        algorithm="HS256",
    )
    respuesta = cliente.get("/auth/yo", headers={"Authorization": f"Bearer {falso}"})
    assert respuesta.status_code == 401


def test_token_vencido_no_sirve(cliente, cuenta_a):
    yo = cliente.get("/auth/yo", headers=cuenta_a.headers).json()
    vencido = jwt.encode(
        {
            "sub": yo["id"],
            "agencia_id": yo["agencia_id"],
            "exp": datetime.now(UTC) - timedelta(minutes=1),
        },
        get_settings().jwt_secret,
        algorithm="HS256",
    )
    respuesta = cliente.get("/auth/yo", headers={"Authorization": f"Bearer {vencido}"})
    assert respuesta.status_code == 401


def test_token_con_agencia_ajena_no_encuentra_al_usuario(cliente, cuenta_a, cuenta_b):
    """Aunque un bug firmara un token con la agencia equivocada, RLS no deja pasar."""
    usuario_a = cliente.get("/auth/yo", headers=cuenta_a.headers).json()
    agencia_b = cliente.get("/auth/yo", headers=cuenta_b.headers).json()["agencia_id"]
    token = crear_token(uuid.UUID(usuario_a["id"]), uuid.UUID(agencia_b))
    respuesta = cliente.get("/auth/yo", headers={"Authorization": f"Bearer {token}"})
    assert respuesta.status_code == 401


def test_vendedor_nuevo_tiene_que_cambiar_la_password_antes_de_operar(cliente, cuenta_a):
    cliente.post(
        "/usuarios",
        headers=cuenta_a.headers,
        json={
            "nombre": "Vendedor",
            "email": "vendedor@autos-maipu.com",
            "sucursal_id": cuenta_a.sucursal_id,
            "password_inicial": "clave-inicial",
        },
    )
    respuesta = cliente.post(
        "/auth/login", json={"email": "vendedor@autos-maipu.com", "password": "clave-inicial"}
    )
    assert respuesta.json()["debe_cambiar_password"] is True
    headers = {"Authorization": f"Bearer {respuesta.json()['access_token']}"}

    bloqueado = cliente.get("/vehiculos", headers=headers)
    assert bloqueado.status_code == 403
    # El frontend lo distingue de un 403 de permisos por el motivo.
    assert bloqueado.headers["x-motivo"] == "cambiar_password"
    assert cliente.get("/auth/yo", headers=headers).status_code == 200

    cambio = cliente.post(
        "/auth/cambiar-password",
        headers=headers,
        json={"password_actual": "clave-inicial", "password_nueva": "clave-propia"},
    )
    assert cambio.status_code == 204
    assert cliente.get("/vehiculos", headers=headers).status_code == 200
    login(cliente, "vendedor@autos-maipu.com", "clave-propia")


def test_cambiar_password_exige_la_actual(cliente, cuenta_a):
    respuesta = cliente.post(
        "/auth/cambiar-password",
        headers=cuenta_a.headers,
        json={"password_actual": "no-es-esta", "password_nueva": "clave-nueva-123"},
    )
    assert respuesta.status_code == 400


def test_vendedor_desactivado_pierde_el_acceso_de_inmediato(cliente, cuenta_a, vendedor_a):
    yo = cliente.get("/auth/yo", headers=vendedor_a).json()
    desactivar = cliente.patch(
        f"/usuarios/{yo['id']}", headers=cuenta_a.headers, json={"activo": False}
    )
    assert desactivar.status_code == 200

    assert cliente.get("/vehiculos", headers=vendedor_a).status_code == 401
    respuesta = cliente.post(
        "/auth/login", json={"email": "vendedor@autos-maipu.com", "password": "clave-propia"}
    )
    assert respuesta.status_code == 401


def test_la_password_se_guarda_cifrada(cliente, cuenta_a, engine_dueno):
    with engine_dueno.connect() as conn:
        guardado = conn.scalar(
            text("SELECT password_hash FROM usuario WHERE email = 'dueno@autos-maipu.com'")
        )
    assert guardado.startswith("$argon2id$")
    assert "clave-del-dueno" not in guardado


def test_la_funcion_de_login_solo_devuelve_el_email_pedido(sesion, cliente):
    alta_agencia(cliente, "autos-maipu")
    alta_agencia(cliente, "motos-lujan")
    filas = sesion.execute(text("SELECT * FROM auth_buscar_usuario('dueno@autos-maipu.com')")).all()
    assert len(filas) == 1
    # Y fuera de esa función, el rol de la app sigue sin ver usuarios.
    assert sesion.scalar(text("SELECT count(*) FROM usuario")) == 0


def test_un_403_de_permisos_no_lleva_motivo(cliente, vendedor_a):
    respuesta = cliente.get("/usuarios", headers=vendedor_a)
    assert respuesta.status_code == 403
    assert "x-motivo" not in respuesta.headers


def test_cors_deja_pasar_solo_al_sitio(cliente):
    def preflight(origen: str):
        return cliente.options(
            "/vehiculos",
            headers={
                "Origin": origen,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )

    permitido = preflight("http://localhost:5173")
    assert permitido.status_code == 200
    assert permitido.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-credentials" not in permitido.headers
    otro = preflight("https://sitio-ajeno.com")
    assert "access-control-allow-origin" not in otro.headers
    # Una respuesta común también expone el motivo de un 403.
    respuesta = cliente.get("/health", headers={"Origin": "http://localhost:5173"})
    assert "X-Motivo" in respuesta.headers["access-control-expose-headers"]
