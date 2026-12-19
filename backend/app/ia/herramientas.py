"""Herramientas del asistente interno: lo que el modelo puede pedirle al sistema.

Reglas de diseño:
- La agencia y el usuario nunca son parámetros: salen de la sesión. El modelo no puede
  pedir datos de otra agencia porque no tiene cómo nombrarla, y RLS lo impide igual.
- Las que escriben llaman a las mismas funciones que los endpoints de la API: los
  permisos por rol (el vendedor solo con sus clientes, sin costos) están en un solo lugar.
- Devuelven lo mínimo que el modelo necesita, en JSON compacto: cada token de un
  resultado se paga en esta llamada y en todas las que siguen de la conversación.
- Un error vuelve al modelo como texto (is_error): puede corregir los datos o
  explicárselo al usuario. Nunca se le muestran detalles internos.
"""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api import clientes, metricas, presupuestos, textos, ventas
from app.core.fechas import ZONA, ahora, hoy
from app.db.texto import contiene
from app.models import Cliente, Consignacion, PagoVenta, Sucursal, Usuario, Vehiculo, Venta
from app.models.enums import (
    Carroceria,
    Combustible,
    EstadoVehiculo,
    EstadoVenta,
    Moneda,
    Rol,
    TipoPago,
    TipoVehiculo,
)
from app.schemas.cliente import ClienteCrear
from app.schemas.presupuesto import PresupuestoCrear

log = logging.getLogger(__name__)

EN_STOCK = metricas.EN_STOCK
ESCRITURAS = {"crear_cliente", "crear_presupuesto"}  # las que crean datos


@dataclass(frozen=True)
class Resultado:
    contenido: str  # lo que lee el modelo
    es_error: bool = False
    creado_id: str | None = None  # id de lo que se creó, para mostrarlo en la interfaz


# --- buscar_vehiculos --------------------------------------------------------------------


class BuscarVehiculos(BaseModel):
    model_config = ConfigDict(extra="forbid")

    texto: str | None = Field(default=None, max_length=60)
    estado: Literal["en_stock", *[e.value for e in EstadoVehiculo]] = "en_stock"
    tipo_vehiculo: TipoVehiculo | None = None
    carroceria: Carroceria | None = None
    combustible: Combustible | None = None
    anio_min: int | None = Field(default=None, ge=1900, le=2100)
    dias_en_stock_min: int | None = Field(default=None, ge=0, le=3650)
    precio_max: Decimal | None = Field(default=None, gt=0)
    moneda: Moneda | None = None
    recibe_permuta: bool | None = None
    orden: Literal["mas_dias_en_stock", "mas_recientes", "precio_menor", "precio_mayor"] = (
        "mas_dias_en_stock"
    )
    limite: int = Field(default=10, ge=1, le=20)


def _dias_en_stock(vehiculo: Vehiculo) -> int:
    # Por ahora el ingreso es la fecha de carga en el sistema.
    return (hoy() - vehiculo.creado_en.astimezone(ZONA).date()).days


def buscar_vehiculos(datos: BuscarVehiculos, db: Session, usuario: Usuario) -> Resultado:
    filtros = []
    if datos.estado == "en_stock":
        filtros.append(Vehiculo.estado.in_(EN_STOCK))
    else:
        filtros.append(Vehiculo.estado == datos.estado)
    for palabra in (datos.texto or "").split()[:4]:
        nombre = func.concat_ws(" ", Vehiculo.marca, Vehiculo.modelo, Vehiculo.version)
        filtros.append(contiene(nombre, palabra))
    if datos.tipo_vehiculo:
        filtros.append(Vehiculo.tipo_vehiculo == datos.tipo_vehiculo)
    if datos.carroceria:
        filtros.append(Vehiculo.carroceria == datos.carroceria)
    if datos.combustible:
        filtros.append(Vehiculo.combustible == datos.combustible)
    if datos.anio_min:
        filtros.append(Vehiculo.anio >= datos.anio_min)
    if datos.dias_en_stock_min is not None:
        limite = ahora().replace(hour=0, minute=0, second=0, microsecond=0)
        filtros.append(Vehiculo.creado_en < limite - timedelta(days=datos.dias_en_stock_min - 1))
    if datos.precio_max is not None:
        if datos.moneda is None:
            return Resultado("Para filtrar por precio indicá también la moneda", es_error=True)
        filtros.append(Vehiculo.precio <= datos.precio_max)
    if datos.moneda is not None:
        filtros.append(Vehiculo.moneda_precio == datos.moneda)
    if datos.recibe_permuta is not None:
        filtros.append(Vehiculo.recibe_permuta == datos.recibe_permuta)

    orden = {
        "mas_dias_en_stock": Vehiculo.creado_en.asc(),
        "mas_recientes": Vehiculo.creado_en.desc(),
        "precio_menor": Vehiculo.precio.asc(),
        "precio_mayor": Vehiculo.precio.desc(),
    }[datos.orden]
    total = db.scalar(select(func.count()).select_from(Vehiculo).where(*filtros))
    filas = db.execute(
        select(Vehiculo, Sucursal.nombre)
        .join(Sucursal, Sucursal.id == Vehiculo.sucursal_id)
        .where(*filtros)
        .order_by(orden, Vehiculo.id)
        .limit(datos.limite)
    ).all()

    ve_costos = usuario.rol == Rol.DUENO
    vehiculos = []
    for v, sucursal in filas:
        fila = {
            "id": str(v.id),
            "vehiculo": " ".join(filter(None, [v.marca, v.modelo, v.version])),
            "anio": v.anio,
            "km": v.kilometraje,
            "combustible": v.combustible.value,
            "precio": _numero(v.precio),
            "moneda": v.moneda_precio.value,
            "estado": v.estado.value,
            "sucursal": sucursal,
            "dias_en_stock": _dias_en_stock(v),
        }
        if v.recibe_permuta:  # solo si es sí: el resto de las filas no paga el campo
            fila["recibe_permuta"] = True
        if ve_costos:  # el vendedor nunca recibe el costo, tampoco por el asistente
            fila["costo"] = _numero(v.costo) if v.costo is not None else None
            fila["moneda_costo"] = v.moneda_costo.value if v.moneda_costo else None
        vehiculos.append(fila)
    return Resultado(_json({"total": total, "mostrados": len(vehiculos), "vehiculos": vehiculos}))


# --- buscar_clientes ---------------------------------------------------------------------


class BuscarClientes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    texto: str = Field(min_length=1, max_length=80)


def _cliente_para_el_modelo(cliente: Cliente) -> dict[str, Any]:
    # Datos personales mínimos: alcanza para distinguir homónimos sin mandar el DNI
    # completo, el teléfono ni el email a un servicio externo.
    return {
        "id": str(cliente.id),
        "nombre": f"{cliente.nombre} {cliente.apellido}",
        "dni_termina_en": cliente.dni[-3:] if cliente.dni else None,
    }


def buscar_clientes(datos: BuscarClientes, db: Session, usuario: Usuario) -> Resultado:
    encontrados = clientes.listar(db, usuario, buscar=datos.texto, limite=10, desde=0)
    return Resultado(_json({"clientes": [_cliente_para_el_modelo(c) for c in encontrados]}))


# --- buscar_info_agencia ------------------------------------------------------------------


class BuscarInfoAgencia(BaseModel):
    model_config = ConfigDict(extra="forbid")

    texto: str = Field(min_length=1, max_length=200)


def buscar_info_agencia(datos: BuscarInfoAgencia, db: Session, usuario: Usuario) -> Resultado:
    encontrados = textos.buscar(db, datos.texto, limite=3)
    if encontrados:
        return Resultado(
            _json({"textos": [{"titulo": t.titulo, "contenido": t.contenido} for t in encontrados]})
        )
    # Sin coincidencias, los títulos cargados le sirven al modelo para reintentar con
    # otras palabras, o para decir con seguridad que la agencia no cargó ese tema.
    return Resultado(_json({"textos": [], "titulos_cargados": textos.titulos(db)}))


# --- ver_ventas --------------------------------------------------------------------------


class VerVentas(BaseModel):
    model_config = ConfigDict(extra="forbid")

    desde: date | None = None
    hasta: date | None = None
    limite: int = Field(default=10, ge=1, le=20)


def ver_ventas(datos: VerVentas, db: Session, usuario: Usuario) -> Resultado:
    """Ventas confirmadas del período: totales por moneda y las más recientes.

    El vendedor ve solo las suyas y sin ganancia (mismo filtro que la API).
    """
    if datos.desde and datos.hasta and datos.desde > datos.hasta:
        return Resultado("`desde` no puede ser posterior a `hasta`", es_error=True)
    filtros = [Venta.estado == EstadoVenta.CONFIRMADA]
    if datos.desde:
        filtros.append(Venta.fecha >= datos.desde)
    if datos.hasta:
        filtros.append(Venta.fecha <= datos.hasta)
    filas = db.execute(
        ventas.visibles(usuario)
        .add_columns(Vehiculo, Cliente, Usuario.nombre)
        .join(Vehiculo, Vehiculo.id == Venta.vehiculo_id)
        .join(Cliente, Cliente.id == Venta.cliente_id)
        .join(Usuario, Usuario.id == Venta.usuario_id)
        .where(*filtros)
        .order_by(Venta.fecha.desc(), Venta.creado_en.desc(), Venta.id)
    ).all()
    con_permuta = set(
        db.scalars(
            select(PagoVenta.venta_id).where(
                PagoVenta.tipo == TipoPago.PERMUTA,
                PagoVenta.venta_id.in_([venta.id for venta, *_ in filas]),
            )
        )
    )

    es_dueno = usuario.rol == Rol.DUENO
    # La ganancia de un consignado sale del acuerdo.
    consignaciones = {
        c.vehiculo_id: c
        for c in db.scalars(
            select(Consignacion).where(
                Consignacion.vehiculo_id.in_([vehiculo.id for _, vehiculo, *_ in filas])
            )
        )
    }
    totales: dict[Moneda, dict[str, Any]] = {}
    lista = []
    for i, (venta, vehiculo, cliente, vendedor) in enumerate(filas):
        total = totales.setdefault(venta.moneda, {"cantidad": 0, "monto": Decimal(0)})
        total["cantidad"] += 1
        total["monto"] += venta.precio_final
        ganancia = None
        if es_dueno:
            ganancia = ventas.ganancia(venta, vehiculo, consignaciones.get(vehiculo.id))
        if es_dueno:  # la ganancia que no se puede calcular se cuenta aparte
            if ganancia is None:
                total["sin_ganancia"] = total.get("sin_ganancia", 0) + 1
            else:
                total["ganancia"] = total.get("ganancia", Decimal(0)) + ganancia
        if i >= datos.limite:
            continue
        fila = {
            "fecha": venta.fecha.isoformat(),
            "vehiculo": " ".join(filter(None, [vehiculo.marca, vehiculo.modelo, vehiculo.version])),
            "anio": vehiculo.anio,
            "cliente": f"{cliente.nombre} {cliente.apellido}",
            "precio": _numero(venta.precio_final),
            "moneda": venta.moneda.value,
        }
        if venta.id in con_permuta:  # solo si es sí, como recibe_permuta
            fila["con_permuta"] = True
        if es_dueno:
            fila["vendedor"] = vendedor
            fila["ganancia"] = _numero(ganancia) if ganancia is not None else None
        lista.append(fila)
    resumen = [
        {
            "moneda": moneda.value,
            **{k: _numero(v) if isinstance(v, Decimal) else v for k, v in total.items()},
        }
        for moneda, total in totales.items()
    ]
    return Resultado(
        _json({"total": len(filas), "totales": resumen, "mostradas": len(lista), "ventas": lista})
    )


# --- ver_metricas ------------------------------------------------------------------------


class VerMetricas(BaseModel):
    model_config = ConfigDict(extra="forbid")

    desde: date | None = None
    hasta: date | None = None


def _por_moneda(montos) -> dict[str, int | float]:
    # {"USD": 4500} en vez de [{"moneda": "USD", "monto": "4500.00"}]: menos tokens.
    return {m.moneda.value: _numero(m.monto) for m in montos}


def ver_metricas(datos: VerMetricas, db: Session, usuario: Usuario) -> Resultado:
    """Las métricas del dueño, las mismas que la API, en JSON compacto."""
    if usuario.rol != Rol.DUENO:
        return Resultado("Las métricas las ve solo el dueño", es_error=True)
    m = metricas.calcular(db, *metricas.periodo(datos.desde, datos.hasta))
    stock, deuda = m.stock, m.deuda_consignantes
    resultado = {
        "desde": m.fecha_desde.isoformat(),
        "hasta": m.fecha_hasta.isoformat(),
        "vendidos": m.vendidos,
        "ganancia": _por_moneda(m.ganancia),
        "sin_ganancia": m.sin_ganancia,
        "dias_hasta_vender": _numero_o_nulo(m.dias_hasta_vender),
        "por_mes": [  # solo los meses con ventas
            {"mes": mes.mes, "vendidos": mes.vendidos, "ganancia": _por_moneda(mes.ganancia)}
            | ({"sin_ganancia": mes.sin_ganancia} if mes.sin_ganancia else {})
            for mes in m.por_mes
            if mes.vendidos
        ],
        "por_vendedor": [
            {
                "nombre": v.nombre,
                "vendidos": v.vendidos,
                "facturado": _por_moneda(v.facturado),
                "ganancia": _por_moneda(v.ganancia),
            }
            for v in m.por_vendedor
        ],
        "stock": {
            "vehiculos": stock.vehiculos,
            "dias_promedio": _numero_o_nulo(stock.dias_promedio),
            "capital_invertido": _por_moneda(stock.capital_invertido),
            "sin_costo": stock.sin_costo,
        },
        "deuda_consignantes": {
            "total": _por_moneda(deuda.total),
            "consignaciones": deuda.consignaciones,
            "sin_calcular": deuda.sin_calcular,
        },
    }
    return Resultado(_json(resultado))


# --- crear_cliente y crear_presupuesto ---------------------------------------------------


class CrearCliente(ClienteCrear):
    model_config = ConfigDict(extra="forbid")


class CrearPresupuesto(PresupuestoCrear):
    model_config = ConfigDict(extra="forbid")


def crear_cliente(datos: CrearCliente, db: Session, usuario: Usuario) -> Resultado:
    cliente = clientes.crear(ClienteCrear(**datos.model_dump()), db, usuario)
    return Resultado(_json(_cliente_para_el_modelo(cliente)), creado_id=str(cliente.id))


def crear_presupuesto(datos: CrearPresupuesto, db: Session, usuario: Usuario) -> Resultado:
    p = presupuestos.crear(PresupuestoCrear(**datos.model_dump()), db, usuario)
    resumen = {
        "id": str(p.id),
        "numero": p.numero,  # el usuario lo nombra así: "el presupuesto 42"
        "precio": _numero(p.precio),
        "moneda": p.moneda.value,
        "fecha_emision": p.fecha_emision.isoformat(),
        "vence": p.fecha_vencimiento.isoformat(),
        "estado": p.estado.value,
    }
    if p.sena is not None:  # vehículo señado por este cliente: la seña se descuenta
        resumen["sena"] = {"monto": _numero(p.sena.monto), "moneda": p.sena.moneda.value}
        resumen["saldo"] = _numero(p.saldo)
    return Resultado(_json(resumen), creado_id=str(p.id))


# --- Definiciones para la API ------------------------------------------------------------

# Escritas a mano: la descripción es lo que el modelo lee para decidir cuándo y cómo
# usar cada herramienta, así que vale más que sea clara que generada.
DEFINICIONES: list[dict[str, Any]] = [
    {
        "name": "buscar_vehiculos",
        "description": (
            "Busca vehículos de la agencia con filtros y devuelve los datos principales, "
            "incluidos los días en stock. Sin filtros devuelve el stock actual (disponibles, "
            "en preparación y señados), los que llevan más días primero. Devuelve el total "
            "de coincidencias y como mucho `limite` filas. El costo aparece solo si el "
            "usuario es el dueño."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "texto": {
                    "type": "string",
                    "description": "Marca, modelo o versión, p. ej. 'corolla' o 'gol trend'",
                },
                "estado": {
                    "type": "string",
                    "enum": list(BuscarVehiculos.model_fields["estado"].annotation.__args__),
                    "description": "en_stock (por defecto) = disponible + en_preparacion + senado",
                },
                "tipo_vehiculo": {"type": "string", "enum": [e.value for e in TipoVehiculo]},
                "carroceria": {"type": "string", "enum": [e.value for e in Carroceria]},
                "combustible": {"type": "string", "enum": [e.value for e in Combustible]},
                "anio_min": {"type": "integer", "description": "Año mínimo del modelo"},
                "dias_en_stock_min": {
                    "type": "integer",
                    "description": "Solo los que llevan al menos esta cantidad de días en stock",
                },
                "precio_max": {
                    "type": "number",
                    "description": "Precio de venta máximo; requiere `moneda`",
                },
                "moneda": {
                    "type": "string",
                    "enum": [e.value for e in Moneda],
                    "description": "Solo vehículos publicados en esta moneda",
                },
                "recibe_permuta": {
                    "type": "boolean",
                    "description": "true: solo los que aceptan otro vehículo como parte de pago",
                },
                "orden": {
                    "type": "string",
                    "enum": ["mas_dias_en_stock", "mas_recientes", "precio_menor", "precio_mayor"],
                },
                "limite": {"type": "integer", "description": "Entre 1 y 20 (por defecto 10)"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "buscar_clientes",
        "description": (
            "Busca clientes por nombre, apellido, DNI o teléfono. El vendedor solo encuentra "
            "los clientes que cargó él. Devuelve id, nombre y los últimos 3 dígitos del DNI."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"texto": {"type": "string", "description": "Lo que dijo el usuario"}},
            "required": ["texto"],
            "additionalProperties": False,
        },
    },
    {
        "name": "buscar_info_agencia",
        "description": (
            "Busca en los textos que cargó la agencia: financiación, garantía, horarios, "
            "permutas, documentación, formas de pago y otras condiciones. Usala para "
            "cualquier pregunta sobre cómo trabaja la agencia, no sobre un vehículo. La "
            "búsqueda es por palabras, no por significado: incluí sinónimos (p. ej. "
            "'financiacion cuotas credito prendario'). Devuelve hasta 3 textos; si no "
            "encuentra nada, devuelve los títulos cargados para que reintentes."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "texto": {"type": "string", "description": "Palabras clave y sinónimos"},
            },
            "required": ["texto"],
            "additionalProperties": False,
        },
    },
    {
        "name": "ver_ventas",
        "description": (
            "Ventas confirmadas de la agencia en un período (sin fechas, todas). Devuelve "
            "el total, los totales por moneda y las ventas más recientes, como mucho "
            "`limite`. El vendedor ve solo sus ventas. Vendedor y ganancia aparecen solo "
            "si el usuario es el dueño; la ganancia queda en null si falta el costo del "
            "vehículo y `sin_ganancia` cuenta esas ventas."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "desde": {
                    "type": "string",
                    "format": "date",
                    "description": "Primer día incluido, AAAA-MM-DD",
                },
                "hasta": {
                    "type": "string",
                    "format": "date",
                    "description": "Último día incluido, AAAA-MM-DD",
                },
                "limite": {
                    "type": "integer",
                    "description": "Ventas a listar, de 1 a 20 (por defecto 10)",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "ver_metricas",
        "description": (
            "Métricas del negocio, solo para el dueño: vehículos vendidos y ganancia del "
            "período (total y por mes con ventas), días promedio de la carga a la venta y "
            "ventas por vendedor. Además, de hoy: vehículos en stock con su antigüedad "
            "promedio, capital invertido (costo de los propios en stock) y deuda con "
            "consignantes (lo que falta liquidarles). Sin fechas, los últimos 12 meses. Los "
            "montos van por moneda: no sumes pesos con dólares. `sin_ganancia` y "
            "`sin_costo` cuentan los que no entran en el total por falta de datos; "
            "`sin_calcular` cuenta las deudas que todavía no se pueden calcular."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "desde": {
                    "type": "string",
                    "format": "date",
                    "description": "Primer día incluido, AAAA-MM-DD",
                },
                "hasta": {
                    "type": "string",
                    "format": "date",
                    "description": "Último día incluido, AAAA-MM-DD (por defecto, hoy)",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "crear_cliente",
        "description": (
            "Da de alta un cliente nuevo, asignado al usuario actual. Usala solo con datos "
            "que dio el usuario y después de buscarlo con buscar_clientes para no duplicarlo."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "nombre": {"type": "string"},
                "apellido": {"type": "string"},
                "dni": {"type": "string", "description": "7 u 8 dígitos; opcional"},
                "telefono": {"type": "string"},
                "email": {"type": "string"},
            },
            "required": ["nombre", "apellido"],
            "additionalProperties": False,
        },
    },
    {
        "name": "crear_presupuesto",
        "description": (
            "Crea un presupuesto vigente de un vehículo para un cliente. Los ids salen de "
            "buscar_vehiculos y buscar_clientes. Sin precio usa el precio de venta del "
            "vehículo. El presupuesto queda guardado pero no se le envía al cliente: el "
            "usuario lo revisa y comparte el link desde la sección Presupuestos."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "vehiculo_id": {"type": "string"},
                "cliente_id": {"type": "string"},
                "precio": {
                    "type": "number",
                    "description": "Solo si el usuario pidió otro precio; requiere `moneda`",
                },
                "moneda": {"type": "string", "enum": [e.value for e in Moneda]},
                "validez_dias": {
                    "type": "integer",
                    "description": "Días de validez, de 1 a 90 (por defecto 7)",
                },
                "observaciones": {
                    "type": "string",
                    "description": "Condiciones que pidió el usuario, p. ej. forma de pago",
                },
            },
            "required": ["vehiculo_id", "cliente_id"],
            "additionalProperties": False,
        },
    },
]

_HERRAMIENTAS: dict[str, tuple[type[BaseModel], Callable[..., Resultado]]] = {
    "buscar_vehiculos": (BuscarVehiculos, buscar_vehiculos),
    "buscar_clientes": (BuscarClientes, buscar_clientes),
    "buscar_info_agencia": (BuscarInfoAgencia, buscar_info_agencia),
    "ver_ventas": (VerVentas, ver_ventas),
    "ver_metricas": (VerMetricas, ver_metricas),
    "crear_cliente": (CrearCliente, crear_cliente),
    "crear_presupuesto": (CrearPresupuesto, crear_presupuesto),
}


def ejecutar(nombre: str, entrada: dict[str, Any], db: Session, usuario: Usuario) -> Resultado:
    """Corre una herramienta con el usuario de la sesión. Nunca lanza: los errores vuelven
    al modelo como resultado, para que corrija o le explique al usuario."""
    if nombre not in _HERRAMIENTAS:
        return Resultado(f"No existe la herramienta {nombre}", es_error=True)
    modelo, funcion = _HERRAMIENTAS[nombre]
    try:
        datos = modelo.model_validate(entrada)
        return funcion(datos, db, usuario)
    except ValidationError as error:
        problemas = "; ".join(
            f"{'.'.join(map(str, e['loc'])) or 'datos'}: {e['msg']}" for e in error.errors()
        )
        return Resultado(f"Datos inválidos: {problemas}", es_error=True)
    except HTTPException as error:  # las mismas reglas y mensajes que la API
        db.rollback()
        return Resultado(str(error.detail), es_error=True)
    except Exception:
        db.rollback()
        log.exception("Falló la herramienta %s", nombre)
        return Resultado(
            "Error interno al ejecutar la herramienta. No reintentes: avisale al usuario.",
            es_error=True,
        )


def _numero(valor: Decimal) -> int | float:
    return int(valor) if valor == valor.to_integral_value() else float(valor)


def _numero_o_nulo(valor: Decimal | None) -> int | float | None:
    return None if valor is None else _numero(valor)


def _json(datos: Any) -> str:
    return json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
