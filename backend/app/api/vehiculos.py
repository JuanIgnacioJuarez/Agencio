"""Stock de vehículos.

Permisos (docs, "Roles y permisos"):
- Ver el stock: dueño y vendedor. El vendedor nunca recibe el costo.
- Cargar y editar: dueño y vendedor; el vendedor no puede cargar ni cambiar el costo.
- Archivar y borrar: solo el dueño. El borrado real, solo si no tiene señas,
  presupuestos ni ventas, y si no entró por la permuta de una venta.
- Trasladar entre sucursales: dueño y vendedor. Cada traslado queda registrado.

Cada cambio de precio queda en CambioPrecio; si lo hace un vendedor, se avisa al dueño.
Un vehículo propio sin costo genera un aviso de costo pendiente; uno en consignación sin
acuerdo, un aviso de acuerdo pendiente. Un consignado con acuerdo no cambia de origen y
se retira desde la consignación, no se archiva.
"""

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, exists, or_, select

from app.almacenamiento import Almacen, get_almacen
from app.api.deps import DB, Dueno, UsuarioActual
from app.api.equipo import obtener_sucursal
from app.api.notificaciones import (
    avisar_acuerdo_pendiente,
    avisar_cambio_de_precio,
    avisar_costo_pendiente,
    necesita_costo,
    precio_legible,
    resolver_aviso,
    resolver_costo_pendiente,
)
from app.archivos_foto import borrar_foto
from app.db.texto import contiene
from app.models import (
    CambioPrecio,
    Consignacion,
    FotoVehiculo,
    MovimientoVehiculo,
    PagoVenta,
    Presupuesto,
    Sena,
    Usuario,
    Vehiculo,
    Venta,
)
from app.models.enums import (
    EstadoConsignacion,
    EstadoVehiculo,
    Origen,
    Rol,
    TipoNotificacion,
    TipoVehiculo,
)
from app.schemas.vehiculo import (
    ESTADOS_EDITABLES,
    CambioPrecioSalida,
    MovimientoSalida,
    Traslado,
    VehiculoCrear,
    VehiculoDueno,
    VehiculoEditar,
    VehiculoVendedor,
    validar_reglas_vehiculo,
)

log = logging.getLogger(__name__)

router = APIRouter(prefix="/vehiculos", tags=["vehículos"])

CAMPOS_DE_COSTO = {"costo", "moneda_costo"}
# Señado se puede trasladar (por ejemplo, para entregarlo); vendido y retirado, no.
ESTADOS_TRASLADABLES = ESTADOS_EDITABLES | {EstadoVehiculo.SENADO}
CAMPOS_DEL_MODELO = set(VehiculoCrear.model_fields) - {"sucursal_id"}
# Campos que la base no acepta vacíos: en una edición no se pueden mandar como null.
CAMPOS_OBLIGATORIOS = {
    nombre for nombre, campo in VehiculoCrear.model_fields.items() if campo.is_required()
} | {"recibe_permuta"}


def para(usuario: Usuario, vehiculo: Vehiculo) -> VehiculoDueno | VehiculoVendedor:
    """Arma la respuesta según el rol: el vendedor no recibe los campos de costo."""
    if usuario.rol == Rol.DUENO:
        return VehiculoDueno.model_validate(vehiculo)
    return VehiculoVendedor.model_validate(vehiculo)


def _sin_permiso_de_costo() -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN, "Solo el dueño puede cargar o ver el costo")


def _consignacion(db: DB, vehiculo_id: uuid.UUID) -> Consignacion | None:
    return db.scalar(select(Consignacion).where(Consignacion.vehiculo_id == vehiculo_id))


def obtener_vehiculo(db: DB, vehiculo_id: uuid.UUID) -> Vehiculo:
    vehiculo = db.get(Vehiculo, vehiculo_id)  # con RLS, uno de otra agencia no existe
    if vehiculo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vehículo no encontrado")
    return vehiculo


AlmacenDep = Annotated[Almacen, Depends(get_almacen)]


def filtro_de_busqueda(texto: str):
    """Cada palabra tiene que aparecer en la marca, el modelo, la versión o la patente.

    Un año ("gol 2015") también vale. Así se busca parado en la playa con lo que se ve
    del auto, sin elegir antes en qué campo.
    """
    condiciones = []
    for palabra in texto.split()[:4]:
        opciones = [
            contiene(Vehiculo.marca, palabra),
            contiene(Vehiculo.modelo, palabra),
            contiene(Vehiculo.version, palabra),
            # La patente se guarda sin espacios ni guiones.
            contiene(Vehiculo.patente, palabra.replace("-", "")),
        ]
        if palabra.isdigit() and len(palabra) == 4:
            opciones.append(Vehiculo.anio == int(palabra))
        condiciones.append(or_(*opciones))
    return and_(*condiciones)


def _con_portadas(
    db: DB, almacen: Almacen, vehiculos: list[VehiculoDueno | VehiculoVendedor]
) -> list[VehiculoDueno | VehiculoVendedor]:
    """Suma la URL de la foto de portada de cada vehículo, con una sola consulta."""
    if not vehiculos:
        return vehiculos
    rutas = dict(
        db.execute(
            select(FotoVehiculo.vehiculo_id, FotoVehiculo.ruta).where(
                FotoVehiculo.vehiculo_id.in_([v.id for v in vehiculos]),
                FotoVehiculo.es_portada,
            )
        ).all()
    )
    for v in vehiculos:
        if v.id in rutas:
            v.portada_url = almacen.url(rutas[v.id])
    return vehiculos


@router.get("", response_model=list[VehiculoDueno] | list[VehiculoVendedor])
def listar(
    db: DB,
    usuario: UsuarioActual,
    almacen: AlmacenDep,
    estado: EstadoVehiculo | None = None,
    sucursal_id: uuid.UUID | None = None,
    tipo_vehiculo: TipoVehiculo | None = None,
    marca: Annotated[str | None, Query(max_length=60)] = None,
    buscar: Annotated[str | None, Query(max_length=80)] = None,
    origen: Origen | None = None,
    sin_acuerdo: bool = False,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desde: Annotated[int, Query(ge=0)] = 0,
):
    """Stock de la agencia. Sin filtro de estado no incluye los archivados (retirados).

    `sin_acuerdo`: los consignados que todavía no tienen acuerdo de consignación.
    """
    consulta = select(Vehiculo)
    if estado is None:
        consulta = consulta.where(Vehiculo.estado != EstadoVehiculo.RETIRADO)
    else:
        consulta = consulta.where(Vehiculo.estado == estado)
    if sucursal_id is not None:
        consulta = consulta.where(Vehiculo.sucursal_id == sucursal_id)
    if tipo_vehiculo is not None:
        consulta = consulta.where(Vehiculo.tipo_vehiculo == tipo_vehiculo)
    if marca:
        consulta = consulta.where(contiene(Vehiculo.marca, marca))
    if origen is not None:
        consulta = consulta.where(Vehiculo.origen == origen)
    if sin_acuerdo:
        consulta = consulta.where(
            Vehiculo.origen == Origen.CONSIGNACION,
            ~exists().where(Consignacion.vehiculo_id == Vehiculo.id),
        )
    if buscar and buscar.strip():
        consulta = consulta.where(filtro_de_busqueda(buscar))
    consulta = consulta.order_by(Vehiculo.creado_en.desc(), Vehiculo.id).offset(desde).limit(limite)
    return _con_portadas(db, almacen, [para(usuario, v) for v in db.scalars(consulta)])


@router.get("/{vehiculo_id}", response_model=VehiculoDueno | VehiculoVendedor)
def ver(vehiculo_id: uuid.UUID, db: DB, usuario: UsuarioActual):
    return para(usuario, obtener_vehiculo(db, vehiculo_id))


@router.post(
    "",
    response_model=VehiculoDueno | VehiculoVendedor,
    status_code=status.HTTP_201_CREATED,
)
def crear(datos: VehiculoCrear, db: DB, usuario: UsuarioActual):
    if usuario.rol != Rol.DUENO and (datos.costo is not None or datos.moneda_costo is not None):
        raise _sin_permiso_de_costo()
    obtener_sucursal(db, datos.sucursal_id)
    vehiculo = Vehiculo(agencia_id=usuario.agencia_id, **datos.model_dump())
    db.add(vehiculo)
    db.flush()  # trae el id, que va en el aviso
    if necesita_costo(vehiculo):
        avisar_costo_pendiente(db, usuario, vehiculo)
    if vehiculo.origen == Origen.CONSIGNACION:  # el acuerdo lo carga el dueño, aparte
        avisar_acuerdo_pendiente(db, usuario, vehiculo)
    db.commit()
    db.refresh(vehiculo)  # devuelve los valores como quedaron en la base
    return para(usuario, vehiculo)


@router.patch("/{vehiculo_id}", response_model=VehiculoDueno | VehiculoVendedor)
def editar(vehiculo_id: uuid.UUID, datos: VehiculoEditar, db: DB, usuario: UsuarioActual):
    cambios = datos.model_dump(exclude_unset=True)
    if usuario.rol != Rol.DUENO and CAMPOS_DE_COSTO & cambios.keys():
        raise _sin_permiso_de_costo()

    vacios = sorted(c for c, valor in cambios.items() if valor is None and c in CAMPOS_OBLIGATORIOS)
    if vacios:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"Estos campos no pueden quedar vacíos: {vacios}"
        )

    vehiculo = obtener_vehiculo(db, vehiculo_id)
    if vehiculo.estado not in ESTADOS_EDITABLES:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Un vehículo {vehiculo.estado.value} no se puede editar",
        )

    consignacion = _consignacion(db, vehiculo.id)
    cambia_origen = cambios.get("origen", vehiculo.origen) != vehiculo.origen
    if cambia_origen and consignacion is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "El vehículo tiene un acuerdo de consignación: no se le cambia el origen",
        )

    # Las reglas que combinan campos se validan sobre el resultado final.
    resultado = {campo: getattr(vehiculo, campo) for campo in CAMPOS_DEL_MODELO}
    resultado.update(cambios)
    try:
        validar_reglas_vehiculo(resultado)
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error

    faltaba_costo = necesita_costo(vehiculo)
    precio_antes, moneda_antes = vehiculo.precio, vehiculo.moneda_precio
    legible_antes = precio_legible(vehiculo)
    for campo, valor in cambios.items():
        setattr(vehiculo, campo, valor)

    if (vehiculo.precio, vehiculo.moneda_precio) != (precio_antes, moneda_antes):
        db.add(
            CambioPrecio(
                agencia_id=usuario.agencia_id,
                vehiculo_id=vehiculo.id,
                usuario_id=usuario.id,
                precio_anterior=precio_antes,
                moneda_anterior=moneda_antes,
                precio_nuevo=vehiculo.precio,
                moneda_nueva=vehiculo.moneda_precio,
            )
        )
        if usuario.rol != Rol.DUENO:
            avisar_cambio_de_precio(db, usuario, vehiculo, legible_antes, precio_legible(vehiculo))

    if cambia_origen and vehiculo.origen == Origen.CONSIGNACION:
        avisar_acuerdo_pendiente(db, usuario, vehiculo)
    elif cambia_origen:
        resolver_aviso(db, vehiculo.id, TipoNotificacion.ACUERDO_PENDIENTE)

    # El aviso se crea cuando empieza a faltar el costo, no en cada edición.
    if not necesita_costo(vehiculo):
        resolver_costo_pendiente(db, vehiculo.id)
    elif not faltaba_costo:
        avisar_costo_pendiente(db, usuario, vehiculo)

    db.commit()
    db.refresh(vehiculo)
    return para(usuario, vehiculo)


@router.delete("/{vehiculo_id}", status_code=status.HTTP_204_NO_CONTENT)
def archivar(vehiculo_id: uuid.UUID, db: DB, _: Dueno) -> None:
    """Archiva el vehículo (pasa a retirado). Para borrarlo del todo, /definitivo."""
    vehiculo = obtener_vehiculo(db, vehiculo_id)
    if vehiculo.estado in {EstadoVehiculo.SENADO, EstadoVehiculo.VENDIDO}:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Un vehículo {vehiculo.estado.value} no se puede archivar",
        )
    consignacion = _consignacion(db, vehiculo.id)
    if consignacion is not None and consignacion.estado == EstadoConsignacion.VIGENTE:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "El vehículo está en consignación: retiralo desde la consignación",
        )
    vehiculo.estado = EstadoVehiculo.RETIRADO
    # Ya no está a la venta: no hace falta ni el costo ni el acuerdo.
    resolver_costo_pendiente(db, vehiculo.id)
    resolver_aviso(db, vehiculo.id, TipoNotificacion.ACUERDO_PENDIENTE)
    db.commit()


@router.delete("/{vehiculo_id}/definitivo", status_code=status.HTTP_204_NO_CONTENT)
def borrar(
    vehiculo_id: uuid.UUID,
    db: DB,
    _: Dueno,
    almacen: AlmacenDep,
) -> None:
    """Borra el vehículo con sus fotos, traslados, cambios de precio y avisos.

    Sirve para corregir una carga por error. Si ya tiene operaciones, se archiva.
    """
    vehiculo = obtener_vehiculo(db, vehiculo_id)
    operaciones = (
        (Sena.vehiculo_id, "tiene señas"),
        (Presupuesto.vehiculo_id, "tiene presupuestos"),
        (Venta.vehiculo_id, "tiene ventas"),
        (PagoVenta.vehiculo_permuta_id, "entró por una permuta"),
    )
    for columna, que in operaciones:
        if db.scalar(select(exists().where(columna == vehiculo.id))):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"El vehículo {que}: no se puede borrar, archivalo",
            )
    rutas = db.scalars(select(FotoVehiculo.ruta).where(FotoVehiculo.vehiculo_id == vehiculo.id))
    rutas = list(rutas)
    db.delete(vehiculo)  # la base borra en cascada fotos, historial y avisos
    db.commit()
    # Primero la fila, después los archivos: lo peor es un archivo huérfano.
    for ruta in rutas:
        try:
            borrar_foto(almacen, ruta)
        except Exception:
            log.exception("No se pudo borrar el archivo %s; queda huérfano", ruta)


# --- Traslados y precios --------------------------------------------------------------


@router.post("/{vehiculo_id}/traslados", response_model=VehiculoDueno | VehiculoVendedor)
def trasladar(vehiculo_id: uuid.UUID, datos: Traslado, db: DB, usuario: UsuarioActual):
    vehiculo = obtener_vehiculo(db, vehiculo_id)
    if vehiculo.estado not in ESTADOS_TRASLADABLES:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Un vehículo {vehiculo.estado.value} no se puede trasladar",
        )
    destino = obtener_sucursal(db, datos.sucursal_destino_id)
    if destino.id == vehiculo.sucursal_id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "El vehículo ya está en esa sucursal"
        )
    db.add(
        MovimientoVehiculo(
            agencia_id=usuario.agencia_id,
            vehiculo_id=vehiculo.id,
            sucursal_origen_id=vehiculo.sucursal_id,
            sucursal_destino_id=destino.id,
            usuario_id=usuario.id,
        )
    )
    vehiculo.sucursal_id = destino.id
    db.commit()
    db.refresh(vehiculo)
    return para(usuario, vehiculo)


@router.get("/{vehiculo_id}/traslados", response_model=list[MovimientoSalida])
def historial_de_traslados(vehiculo_id: uuid.UUID, db: DB, _: UsuarioActual):
    obtener_vehiculo(db, vehiculo_id)
    filas = db.execute(
        select(MovimientoVehiculo, Usuario.nombre)
        .join(Usuario, Usuario.id == MovimientoVehiculo.usuario_id)
        .where(MovimientoVehiculo.vehiculo_id == vehiculo_id)
        .order_by(MovimientoVehiculo.creado_en.desc(), MovimientoVehiculo.id)
    )
    return [
        MovimientoSalida(
            id=m.id,
            sucursal_origen_id=m.sucursal_origen_id,
            sucursal_destino_id=m.sucursal_destino_id,
            usuario_id=m.usuario_id,
            usuario_nombre=nombre,
            fecha=m.creado_en,
        )
        for m, nombre in filas
    ]


@router.get("/{vehiculo_id}/precios", response_model=list[CambioPrecioSalida])
def historial_de_precios(vehiculo_id: uuid.UUID, db: DB, _: UsuarioActual):
    """El precio de venta es público: lo ven el dueño y los vendedores."""
    obtener_vehiculo(db, vehiculo_id)
    filas = db.execute(
        select(CambioPrecio, Usuario.nombre)
        .join(Usuario, Usuario.id == CambioPrecio.usuario_id)
        .where(CambioPrecio.vehiculo_id == vehiculo_id)
        .order_by(CambioPrecio.creado_en.desc(), CambioPrecio.id)
    )
    return [
        CambioPrecioSalida(
            id=c.id,
            precio_anterior=c.precio_anterior,
            moneda_anterior=c.moneda_anterior,
            precio_nuevo=c.precio_nuevo,
            moneda_nueva=c.moneda_nueva,
            usuario_id=c.usuario_id,
            usuario_nombre=nombre,
            fecha=c.creado_en,
        )
        for c, nombre in filas
    ]
