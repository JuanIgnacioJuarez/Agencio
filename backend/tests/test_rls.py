"""Aislamiento entre agencias con Row-Level Security.

Requisito no negociable del proyecto: una agencia nunca ve ni modifica datos de otra.
Todos estos tests se conectan con el rol de la app, igual que la API.
"""

import uuid

import pytest
from sqlalchemy import create_engine, delete, func, select, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.session import fijar_agencia
from app.models import (
    Agencia,
    CambioConsignacion,
    CambioPrecio,
    Cliente,
    Consignacion,
    Conversacion,
    FilaImportacion,
    FotoVehiculo,
    Importacion,
    MovimientoVehiculo,
    Notificacion,
    PagoPresupuesto,
    PagoVenta,
    Presupuesto,
    Sena,
    Sucursal,
    TextoAgencia,
    Usuario,
    Vehiculo,
    Venta,
)
from app.models.enums import Rol
from tests.conftest import (
    DatosAgencia,
    datos_cliente,
    datos_foto,
    datos_presupuesto,
    datos_vehiculo,
)

# Modelo -> columna que indica la agencia dueña de la fila.
TABLAS = {
    Agencia: Agencia.id,
    Sucursal: Sucursal.agencia_id,
    Usuario: Usuario.agencia_id,
    Vehiculo: Vehiculo.agencia_id,
    FotoVehiculo: FotoVehiculo.agencia_id,
    Cliente: Cliente.agencia_id,
    Presupuesto: Presupuesto.agencia_id,
    Conversacion: Conversacion.agencia_id,
    TextoAgencia: TextoAgencia.agencia_id,
    MovimientoVehiculo: MovimientoVehiculo.agencia_id,
    CambioPrecio: CambioPrecio.agencia_id,
    Notificacion: Notificacion.agencia_id,
    Sena: Sena.agencia_id,
    PagoPresupuesto: PagoPresupuesto.agencia_id,
    Venta: Venta.agencia_id,
    PagoVenta: PagoVenta.agencia_id,
    Consignacion: Consignacion.agencia_id,
    CambioConsignacion: CambioConsignacion.agencia_id,
    Importacion: Importacion.agencia_id,
    FilaImportacion: FilaImportacion.agencia_id,
}
MODELOS = pytest.mark.parametrize("modelo", list(TABLAS), ids=lambda m: m.__tablename__)


def contar(sesion: Session, modelo) -> int:
    return sesion.scalar(select(func.count()).select_from(modelo))


# --- Lectura -----------------------------------------------------------------


@MODELOS
def test_sin_agencia_fijada_no_se_ve_ninguna_fila(sesion, agencia_a, agencia_b, modelo):
    assert contar(sesion, modelo) == 0


@MODELOS
def test_cada_agencia_ve_solo_sus_filas(sesion, agencia_a, agencia_b, modelo):
    fijar_agencia(sesion, agencia_a.agencia_id)
    agencias_visibles = set(sesion.scalars(select(TABLAS[modelo])))
    assert agencias_visibles == {agencia_a.agencia_id}


def test_no_se_puede_leer_por_id_una_fila_de_otra_agencia(sesion, agencia_a, agencia_b):
    fijar_agencia(sesion, agencia_a.agencia_id)
    assert sesion.get(Vehiculo, agencia_b.vehiculo_id) is None
    assert sesion.get(Agencia, agencia_b.agencia_id) is None


def test_la_agencia_se_mantiene_despues_de_un_commit(sesion, agencia_a, agencia_b):
    fijar_agencia(sesion, agencia_a.agencia_id)
    assert contar(sesion, Cliente) == 1
    sesion.commit()  # la próxima consulta abre otra transacción
    assert contar(sesion, Cliente) == 1


def test_la_agencia_no_queda_pegada_en_una_conexion_reutilizada(agencia_a):
    """Una conexión que vuelve al pool no puede arrastrar la agencia del request anterior."""
    engine = create_engine(get_settings().database_url, pool_size=1, max_overflow=0)
    Sesiones = sessionmaker(bind=engine)
    try:
        with Sesiones() as primera:
            fijar_agencia(primera, agencia_a.agencia_id)
            assert contar(primera, Cliente) == 1
            primera.commit()
        with Sesiones() as segunda:  # misma conexión física, sin agencia fijada
            assert contar(segunda, Cliente) == 0
    finally:
        engine.dispose()


# --- Escritura ---------------------------------------------------------------


def test_no_se_puede_crear_una_sucursal_en_otra_agencia(sesion, agencia_a, agencia_b):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(Sucursal(agencia_id=agencia_b.agencia_id, nombre="Intrusa", direccion="x"))
    with pytest.raises(DBAPIError, match="row-level security"):
        sesion.flush()


def test_no_se_puede_crear_un_vehiculo_en_otra_agencia(sesion, agencia_a, agencia_b):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(Vehiculo(**datos_vehiculo(agencia_b.agencia_id, agencia_b.sucursal_id)))
    with pytest.raises(DBAPIError, match="row-level security"):
        sesion.flush()


def test_no_se_puede_crear_un_usuario_en_otra_agencia(sesion, agencia_a, agencia_b):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(
        Usuario(
            agencia_id=agencia_b.agencia_id,
            nombre="Intruso",
            email="intruso@ejemplo.com",
            password_hash="x",
            rol=Rol.DUENO,
        )
    )
    with pytest.raises(DBAPIError, match="row-level security"):
        sesion.flush()


def test_no_se_puede_crear_otra_agencia_desde_una_sesion_ajena(sesion, agencia_a):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(Agencia(id=uuid.uuid4(), nombre="Otra", slug="otra", email="otra@ejemplo.com"))
    with pytest.raises(DBAPIError, match="row-level security"):
        sesion.flush()


def test_sin_agencia_fijada_no_se_puede_insertar(sesion):
    agencia_id = uuid.uuid4()
    sesion.add(Agencia(id=agencia_id, nombre="X", slug="x", email="x@ejemplo.com"))
    with pytest.raises(DBAPIError, match="row-level security"):
        sesion.flush()


@MODELOS
def test_no_se_pueden_modificar_filas_de_otra_agencia(sesion, agencia_a, agencia_b, modelo):
    fijar_agencia(sesion, agencia_a.agencia_id)
    columna = TABLAS[modelo]
    resultado = sesion.execute(
        update(modelo).where(columna == agencia_b.agencia_id).values(actualizado_en=func.now())
    )
    assert resultado.rowcount == 0


@MODELOS
def test_no_se_pueden_borrar_filas_de_otra_agencia(sesion, agencia_a, agencia_b, modelo):
    fijar_agencia(sesion, agencia_b.agencia_id)
    antes = contar(sesion, modelo)
    assert antes > 0
    sesion.commit()

    fijar_agencia(sesion, agencia_a.agencia_id)
    resultado = sesion.execute(delete(modelo).where(TABLAS[modelo] == agencia_b.agencia_id))
    assert resultado.rowcount == 0
    sesion.commit()

    fijar_agencia(sesion, agencia_b.agencia_id)
    assert contar(sesion, modelo) == antes


def test_no_se_puede_pasar_una_fila_propia_a_otra_agencia(sesion, agencia_a, agencia_b):
    fijar_agencia(sesion, agencia_a.agencia_id)
    with pytest.raises(DBAPIError, match="row-level security"):
        sesion.execute(
            update(Usuario)
            .where(Usuario.id == agencia_a.usuario_id)
            .values(agencia_id=agencia_b.agencia_id)
        )


# --- Integridad entre agencias -----------------------------------------------


def test_un_vehiculo_no_puede_usar_la_sucursal_de_otra_agencia(sesion, agencia_a, agencia_b):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(Vehiculo(**datos_vehiculo(agencia_a.agencia_id, agencia_b.sucursal_id)))
    with pytest.raises(IntegrityError, match="fk_vehiculo_sucursal_misma_agencia"):
        sesion.flush()


def test_una_foto_no_puede_apuntar_al_vehiculo_de_otra_agencia(sesion, agencia_a, agencia_b):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(datos_foto(agencia_a.agencia_id, agencia_b.vehiculo_id))
    with pytest.raises(IntegrityError, match="fk_foto_vehiculo_misma_agencia"):
        sesion.flush()


def test_un_cliente_no_puede_quedar_asignado_a_un_usuario_de_otra_agencia(
    sesion, agencia_a, agencia_b
):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(
        Cliente(**{**datos_cliente(agencia_a.agencia_id, agencia_b.usuario_id), "dni": None})
    )
    with pytest.raises(IntegrityError, match="fk_cliente_usuario_misma_agencia"):
        sesion.flush()


@pytest.mark.parametrize(
    ("ajena", "restriccion"),
    [
        ("vehiculo_id", "fk_presupuesto_vehiculo_misma_agencia"),
        ("cliente_id", "fk_presupuesto_cliente_misma_agencia"),
        ("sucursal_id", "fk_presupuesto_sucursal_misma_agencia"),
        ("usuario_id", "fk_presupuesto_usuario_misma_agencia"),
    ],
)
def test_un_presupuesto_no_puede_apuntar_a_datos_de_otra_agencia(
    sesion, agencia_a, agencia_b, ajena, restriccion
):
    a, b = agencia_a, agencia_b
    datos = datos_presupuesto(
        a.agencia_id, a.sucursal_id, a.vehiculo_id, a.cliente_id, a.usuario_id
    )
    datos[ajena] = getattr(b, ajena)
    fijar_agencia(sesion, a.agencia_id)
    sesion.add(Presupuesto(**datos))
    with pytest.raises(IntegrityError, match=restriccion):
        sesion.flush()


def test_el_mismo_dni_puede_estar_en_dos_agencias(sesion, agencia_a, agencia_b):
    """El DNI es único por agencia: cada agencia tiene sus clientes (crear_agencia usa el mismo)."""
    fijar_agencia(sesion, agencia_a.agencia_id)
    assert sesion.get(Cliente, agencia_a.cliente_id).dni == "30123456"
    fijar_agencia(sesion, agencia_b.agencia_id)
    assert sesion.get(Cliente, agencia_b.cliente_id).dni == "30123456"


def test_un_usuario_no_puede_usar_la_sucursal_de_otra_agencia(sesion, agencia_a, agencia_b):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(
        Usuario(
            agencia_id=agencia_a.agencia_id,
            sucursal_id=agencia_b.sucursal_id,
            nombre="Vendedor",
            email="vendedor@ejemplo.com",
            password_hash="x",
            rol=Rol.VENDEDOR,
        )
    )
    with pytest.raises(IntegrityError, match="fk_usuario_sucursal_misma_agencia"):
        sesion.flush()


def test_el_email_de_usuario_es_unico_en_toda_la_plataforma(
    sesion, agencia_a: DatosAgencia, agencia_b: DatosAgencia
):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(
        Usuario(
            agencia_id=agencia_a.agencia_id,
            nombre="Copia",
            email="DUENO@motos-lujan.com",  # el email del dueño de la agencia B, en mayúsculas
            password_hash="x",
            rol=Rol.DUENO,
        )
    )
    with pytest.raises(IntegrityError, match="uq_usuario_email"):
        sesion.flush()


@pytest.mark.parametrize(
    ("ajena", "restriccion"),
    [
        ("vehiculo_id", "fk_movimiento_vehiculo_misma_agencia"),
        ("sucursal_destino_id", "fk_movimiento_destino_misma_agencia"),
        ("usuario_id", "fk_movimiento_usuario_misma_agencia"),
    ],
)
def test_un_traslado_no_puede_apuntar_a_datos_de_otra_agencia(
    sesion, agencia_a, agencia_b, ajena, restriccion
):
    a, b = agencia_a, agencia_b
    fijar_agencia(sesion, a.agencia_id)
    otra_sucursal = Sucursal(agencia_id=a.agencia_id, nombre="Sur", direccion="x")
    sesion.add(otra_sucursal)
    sesion.flush()
    datos = {
        "agencia_id": a.agencia_id,
        "vehiculo_id": a.vehiculo_id,
        "sucursal_origen_id": otra_sucursal.id,
        "sucursal_destino_id": a.sucursal_id,
        "usuario_id": a.usuario_id,
    }
    datos[ajena] = getattr(b, ajena.replace("_destino", ""))
    sesion.add(MovimientoVehiculo(**datos))
    with pytest.raises(IntegrityError, match=restriccion):
        sesion.flush()


def test_una_notificacion_no_puede_ir_a_un_usuario_de_otra_agencia(sesion, agencia_a, agencia_b):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(
        Notificacion(
            agencia_id=agencia_a.agencia_id,
            usuario_id=agencia_b.usuario_id,
            tipo="costo_pendiente",
            vehiculo_id=agencia_a.vehiculo_id,
            mensaje="x",
        )
    )
    with pytest.raises(IntegrityError, match="fk_notificacion_usuario_misma_agencia"):
        sesion.flush()


@pytest.mark.parametrize(
    ("ajena", "restriccion"),
    [
        ("vehiculo_id", "fk_sena_vehiculo_misma_agencia"),
        ("cliente_id", "fk_sena_cliente_misma_agencia"),
        ("usuario_id", "fk_sena_usuario_misma_agencia"),
    ],
)
def test_una_sena_no_puede_apuntar_a_datos_de_otra_agencia(
    sesion, agencia_a, agencia_b, ajena, restriccion
):
    a, b = agencia_a, agencia_b
    datos = {
        "agencia_id": a.agencia_id,
        "vehiculo_id": a.vehiculo_id,
        "cliente_id": a.cliente_id,
        "usuario_id": a.usuario_id,
        "monto": 100,
        "moneda": "USD",
        "fecha": "2026-12-12",
        "vencimiento_dias": 7,
    }
    datos[ajena] = getattr(b, ajena)
    fijar_agencia(sesion, a.agencia_id)
    sesion.add(Sena(**datos))
    with pytest.raises(IntegrityError, match=restriccion):
        sesion.flush()


def test_no_puede_haber_dos_senas_vigentes_del_mismo_vehiculo(sesion, agencia_a):
    a = agencia_a
    fijar_agencia(sesion, a.agencia_id)
    for _ in range(2):
        sesion.add(
            Sena(
                agencia_id=a.agencia_id,
                vehiculo_id=a.vehiculo_id,
                cliente_id=a.cliente_id,
                usuario_id=a.usuario_id,
                monto=100,
                moneda="USD",
                fecha="2026-12-12",
                vencimiento_dias=7,
            )
        )
    with pytest.raises(IntegrityError, match="uq_sena_vigente_por_vehiculo"):
        sesion.flush()


def _venta(a, **cambios) -> Venta:
    datos = {
        "agencia_id": a.agencia_id,
        "sucursal_id": a.sucursal_id,
        "vehiculo_id": a.vehiculo_id,
        "cliente_id": a.cliente_id,
        "usuario_id": a.usuario_id,
        "precio_final": 18500,
        "moneda": "USD",
        "fecha": "2026-12-12",
    }
    return Venta(**{**datos, **cambios})


@pytest.mark.parametrize(
    ("ajena", "restriccion"),
    [
        ("vehiculo_id", "fk_venta_vehiculo_misma_agencia"),
        ("cliente_id", "fk_venta_cliente_misma_agencia"),
        ("usuario_id", "fk_venta_usuario_misma_agencia"),
        ("sucursal_id", "fk_venta_sucursal_misma_agencia"),
    ],
)
def test_una_venta_no_puede_apuntar_a_datos_de_otra_agencia(
    sesion, agencia_a, agencia_b, ajena, restriccion
):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(_venta(agencia_a, **{ajena: getattr(agencia_b, ajena)}))
    with pytest.raises(IntegrityError, match=restriccion):
        sesion.flush()


def test_una_permuta_no_puede_apuntar_a_un_vehiculo_de_otra_agencia(sesion, agencia_a, agencia_b):
    fijar_agencia(sesion, agencia_a.agencia_id)
    venta = _venta(agencia_a)
    sesion.add(venta)
    sesion.flush()
    sesion.add(
        PagoVenta(
            agencia_id=agencia_a.agencia_id,
            venta_id=venta.id,
            orden=0,
            tipo="permuta",
            monto=5000,
            moneda="USD",
            vehiculo_permuta_id=agencia_b.vehiculo_id,
            destino_permuta="agencia",
        )
    )
    with pytest.raises(IntegrityError, match="fk_pago_venta_vehiculo_permuta_misma_agencia"):
        sesion.flush()


def test_no_puede_haber_dos_ventas_confirmadas_del_mismo_vehiculo(sesion, agencia_a):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add_all([_venta(agencia_a), _venta(agencia_a)])
    with pytest.raises(IntegrityError, match="uq_venta_confirmada_por_vehiculo"):
        sesion.flush()


@pytest.mark.parametrize(
    ("ajena", "restriccion"),
    [
        ("vehiculo_id", "fk_consignacion_vehiculo_misma_agencia"),
        ("consignante_id", "fk_consignacion_consignante_misma_agencia"),
    ],
)
def test_una_consignacion_no_puede_apuntar_a_datos_de_otra_agencia(
    sesion, agencia_a, agencia_b, ajena, restriccion
):
    datos = {
        "agencia_id": agencia_a.agencia_id,
        "vehiculo_id": agencia_a.vehiculo_id,
        "consignante_id": agencia_a.cliente_id,
        "tipo_acuerdo": "porcentaje",
        "valor_acuerdo": 10,
        "fecha_inicio": "2026-12-12",
    }
    de_b = {"vehiculo_id": agencia_b.vehiculo_id, "consignante_id": agencia_b.cliente_id}
    datos[ajena] = de_b[ajena]
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(Consignacion(**datos))
    with pytest.raises(IntegrityError, match=restriccion):
        sesion.flush()


@pytest.mark.parametrize(
    ("acuerdo", "restriccion"),
    [
        ({"tipo_acuerdo": "porcentaje", "valor_acuerdo": 10, "moneda": "USD"}, "moneda_segun"),
        ({"tipo_acuerdo": "monto_fijo", "valor_acuerdo": 500}, "moneda_segun"),
        ({"tipo_acuerdo": "porcentaje", "valor_acuerdo": 100}, "valor_valido"),
        ({"tipo_acuerdo": "porcentaje", "valor_acuerdo": 10, "liquidado": True}, "liquidacion"),
    ],
)
def test_la_base_valida_el_acuerdo(sesion, agencia_a, acuerdo, restriccion):
    fijar_agencia(sesion, agencia_a.agencia_id)
    sesion.add(
        Consignacion(
            agencia_id=agencia_a.agencia_id,
            vehiculo_id=agencia_a.vehiculo_id,
            consignante_id=agencia_a.cliente_id,
            fecha_inicio="2026-12-12",
            **acuerdo,
        )
    )
    with pytest.raises(IntegrityError, match=restriccion):
        sesion.flush()
