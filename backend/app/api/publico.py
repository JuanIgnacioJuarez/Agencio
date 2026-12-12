"""Panel público y link del presupuesto: lo que ve un comprador, sin sesión.

Nunca se fija una agencia en estas rutas. Todo se lee con las funciones publico_* de la
base, que corren como roles acotados (ver la migración "panel publico y link de
presupuesto"): solo columnas públicas y solo vehículos disponibles. Si un día se tocara
esto por error, la base igual no entrega costo, patente ni datos de clientes.

Un vehículo que no existe, de otra agencia o que no está disponible responde lo mismo:
404. Así no se puede averiguar qué hay en el stock interno.
"""

import re
import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text

from app.almacenamiento import Almacen, get_almacen
from app.api.deps import DB
from app.core.dinero import convertir
from app.core.fechas import hoy
from app.models.enums import (
    Carroceria,
    Combustible,
    EstadoPresupuesto,
    EstadoVehiculo,
    Moneda,
    TipoVehiculo,
    Transmision,
)
from app.schemas.publico import (
    AgenciaPublica,
    Catalogo,
    ContactoAgencia,
    DatosVehiculoPublico,
    DetallePresupuesto,
    EstadoLink,
    OrdenCatalogo,
    PagoPublico,
    PresupuestoPublico,
    SenaPublica,
    VehiculoEnCatalogo,
    VehiculoPublico,
)

router = APIRouter(prefix="/publico", tags=["panel público"])

AlmacenDep = Annotated[Almacen, Depends(get_almacen)]

# Formato de los tokens que genera la API (secrets.token_urlsafe). Uno que no lo cumple
# ni llega a la base.
_FORMATO_TOKEN = re.compile(r"^[A-Za-z0-9_-]{16,64}$")

# Con el vehículo así, el presupuesto ya no se puede cumplir.
_VEHICULO_NO_DISPONIBLE = {EstadoVehiculo.VENDIDO, EstadoVehiculo.RETIRADO}

_AGENCIA_NO_ENCONTRADA = HTTPException(status.HTTP_404_NOT_FOUND, "Agencia no encontrada")


def _url(almacen: Almacen, ruta: str | None) -> str | None:
    return almacen.url(ruta) if ruta else None


def _datos_vehiculo(fila) -> dict:
    return {campo: getattr(fila, campo) for campo in DatosVehiculoPublico.model_fields}


@router.get("/agencias/{slug}", response_model=AgenciaPublica)
def ver_agencia(slug: str, db: DB, almacen: AlmacenDep) -> AgenciaPublica:
    """Encabezado del catálogo: nombre, logo, WhatsApp, si está pausada y las marcas."""
    fila = db.execute(text("SELECT * FROM publico_agencia(:slug)"), {"slug": slug}).one_or_none()
    if fila is None:
        raise _AGENCIA_NO_ENCONTRADA
    return AgenciaPublica(
        nombre=fila.nombre,
        slug=fila.slug,
        whatsapp=fila.whatsapp,
        logo_url=_url(almacen, fila.logo_ruta),
        pausada=fila.pausada,
        marcas=[] if fila.pausada else fila.marcas,
    )


@router.get("/agencias/{slug}/vehiculos", response_model=Catalogo)
def catalogo(
    slug: str,
    db: DB,
    almacen: AlmacenDep,
    tipo_vehiculo: TipoVehiculo | None = None,
    marca: Annotated[str | None, Query(max_length=60)] = None,
    moneda: Moneda | None = None,
    precio_min: Annotated[Decimal | None, Query(ge=0, max_digits=14, decimal_places=2)] = None,
    precio_max: Annotated[Decimal | None, Query(ge=0, max_digits=14, decimal_places=2)] = None,
    anio_min: Annotated[int | None, Query(ge=1900, le=2100)] = None,
    anio_max: Annotated[int | None, Query(ge=1900, le=2100)] = None,
    combustible: Combustible | None = None,
    transmision: Transmision | None = None,
    carroceria: Carroceria | None = None,
    orden: OrdenCatalogo = OrdenCatalogo.RECIENTES,
    limite: Annotated[int, Query(ge=1, le=48)] = 24,
    desde: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> Catalogo:
    """Vehículos disponibles, con filtros opcionales y combinables (docs, sección 6).

    El rango de precio va con su moneda: no hay cotización en el panel público, así que
    solo se comparan precios publicados en la misma moneda.
    """
    if (precio_min is not None or precio_max is not None) and moneda is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Para filtrar por precio elegí la moneda"
        )
    for minimo, maximo, que in ((precio_min, precio_max, "precio"), (anio_min, anio_max, "año")):
        if minimo is not None and maximo is not None and minimo > maximo:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"El {que} mínimo supera al máximo"
            )

    # Una agencia pausada existe pero no muestra nada: la política de la base no deja
    # ver sus vehículos. El aviso lo arma el frontend con /publico/agencias/{slug}.
    existe = db.execute(text("SELECT 1 FROM publico_agencia(:slug)"), {"slug": slug})
    if existe.one_or_none() is None:
        raise _AGENCIA_NO_ENCONTRADA

    filas = db.execute(
        text("""
            SELECT * FROM publico_catalogo(
                :slug, CAST(:tipo AS tipo_vehiculo), :marca, CAST(:moneda AS moneda),
                CAST(:precio_min AS numeric), CAST(:precio_max AS numeric),
                CAST(:anio_min AS integer), CAST(:anio_max AS integer),
                CAST(:combustible AS combustible), CAST(:transmision AS transmision),
                CAST(:carroceria AS carroceria), :orden,
                CAST(:limite AS integer), CAST(:desde AS integer)
            )
        """),
        {
            "slug": slug,
            "tipo": tipo_vehiculo,
            "marca": marca or None,
            "moneda": moneda,
            "precio_min": precio_min,
            "precio_max": precio_max,
            "anio_min": anio_min,
            "anio_max": anio_max,
            "combustible": combustible,
            "transmision": transmision,
            "carroceria": carroceria,
            "orden": orden.value,
            "limite": limite,
            "desde": desde,
        },
    ).all()
    # Una página vacía más allá del final no trae el total: se informa 0.
    return Catalogo(
        total=filas[0].total if filas else 0,
        vehiculos=[
            VehiculoEnCatalogo(
                **_datos_vehiculo(f),
                sucursal_nombre=f.sucursal_nombre,
                portada_url=_url(almacen, f.portada),
            )
            for f in filas
        ],
    )


@router.get("/agencias/{slug}/vehiculos/{vehiculo_id}", response_model=VehiculoPublico)
def ver_vehiculo(slug: str, vehiculo_id: uuid.UUID, db: DB, almacen: AlmacenDep) -> VehiculoPublico:
    """Detalle de un vehículo disponible. Si no se encuentra, el frontend consulta la
    agencia para mostrar el aviso de pausa o el de "ya no está disponible"."""
    fila = db.execute(
        text("SELECT * FROM publico_vehiculo(:slug, :vehiculo_id)"),
        {"slug": slug, "vehiculo_id": vehiculo_id},
    ).one_or_none()
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vehículo no encontrado")
    return VehiculoPublico(
        **_datos_vehiculo(fila),
        descripcion=fila.descripcion,
        sucursal_nombre=fila.sucursal_nombre,
        sucursal_direccion=fila.sucursal_direccion,
        whatsapp=fila.whatsapp,
        fotos=[almacen.url(r) for r in fila.fotos],
    )


def estado_link(
    estado: EstadoPresupuesto,
    vencimiento: date,
    estado_vehiculo: EstadoVehiculo,
    con_sena: bool,
    pausada: bool,
    dia: date,
) -> EstadoLink:
    """Qué muestra el link. El orden importa: la pausa tapa todo lo demás."""
    if pausada:
        return EstadoLink.PAUSADO
    if estado == EstadoPresupuesto.ACEPTADO:
        return EstadoLink.ACEPTADO
    if estado == EstadoPresupuesto.RECHAZADO:
        return EstadoLink.NO_DISPONIBLE
    # Igual que en el panel interno: un vigente cuya fecha pasó se muestra vencido.
    if estado == EstadoPresupuesto.VENCIDO or vencimiento < dia:
        return EstadoLink.VENCIDO
    if estado_vehiculo in _VEHICULO_NO_DISPONIBLE:
        return EstadoLink.NO_DISPONIBLE
    # Señado y este presupuesto no lleva la seña: lo reservó otro cliente.
    if estado_vehiculo == EstadoVehiculo.SENADO and not con_sena:
        return EstadoLink.NO_DISPONIBLE
    return EstadoLink.VIGENTE


@router.get("/presupuestos/{token}", response_model=PresupuestoPublico)
def ver_presupuesto(token: str, db: DB, almacen: AlmacenDep) -> PresupuestoPublico:
    """Página del presupuesto que el vendedor compartió por WhatsApp.

    Vencido, rechazado, con el vehículo vendido o señado por otro cliente, o con la
    agencia pausada: solo el aviso y el contacto, sin los datos del presupuesto.
    """
    no_encontrado = HTTPException(status.HTTP_404_NOT_FOUND, "Presupuesto no encontrado")
    if not _FORMATO_TOKEN.match(token):
        raise no_encontrado
    fila = db.execute(
        text("SELECT * FROM publico_presupuesto(:token)"), {"token": token}
    ).one_or_none()
    if fila is None:
        raise no_encontrado

    estado = estado_link(
        fila.presupuesto_estado,
        fila.fecha_vencimiento,
        fila.estado_vehiculo,
        fila.con_sena,
        fila.agencia_pausada,
        hoy(),
    )
    agencia = ContactoAgencia(
        nombre=fila.agencia_nombre,
        slug=fila.agencia_slug,
        logo_url=_url(almacen, fila.agencia_logo_ruta),
        whatsapp=fila.whatsapp,
    )
    if estado not in {EstadoLink.VIGENTE, EstadoLink.ACEPTADO}:
        return PresupuestoPublico(estado=estado, agencia=agencia, presupuesto=None)

    sena, saldo = None, fila.presupuesto_precio
    if fila.con_sena:
        sena = SenaPublica(monto=fila.sena_monto, moneda=fila.sena_moneda)
        saldo -= convertir(
            fila.sena_monto, fila.sena_moneda, fila.presupuesto_moneda, fila.cotizacion_usd
        )
    return PresupuestoPublico(
        estado=estado,
        agencia=agencia,
        presupuesto=DetallePresupuesto(
            precio=fila.presupuesto_precio,
            moneda=fila.presupuesto_moneda,
            fecha_emision=fila.fecha_emision,
            fecha_vencimiento=fila.fecha_vencimiento,
            observaciones=fila.observaciones,
            cliente_nombre=fila.cliente_nombre,
            vendedor_nombre=fila.vendedor_nombre,
            sucursal_nombre=fila.sucursal_nombre,
            sucursal_direccion=fila.sucursal_direccion,
            vehiculo=DatosVehiculoPublico(**_datos_vehiculo(fila)),
            fotos=[almacen.url(r) for r in fila.fotos],
            cotizacion_usd=fila.cotizacion_usd,
            sena=sena,
            pagos=[PagoPublico(**p) for p in fila.pagos],
            saldo=saldo,
        ),
    )
