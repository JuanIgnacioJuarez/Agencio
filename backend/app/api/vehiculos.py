"""Stock de vehículos.

Permisos (docs, "Roles y permisos"):
- Ver el stock: dueño y vendedor. El vendedor nunca recibe el costo.
- Cargar y editar: dueño y vendedor; el vendedor no puede cargar ni cambiar el costo.
- Archivar: solo el dueño.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import DB, Dueno, UsuarioActual
from app.api.equipo import obtener_sucursal
from app.models import Usuario, Vehiculo
from app.models.enums import EstadoVehiculo, Rol, TipoVehiculo
from app.schemas.vehiculo import (
    ESTADOS_EDITABLES,
    VehiculoCrear,
    VehiculoDueno,
    VehiculoEditar,
    VehiculoVendedor,
    validar_reglas_vehiculo,
)

router = APIRouter(prefix="/vehiculos", tags=["vehículos"])

CAMPOS_DE_COSTO = {"costo", "moneda_costo"}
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


def obtener_vehiculo(db: DB, vehiculo_id: uuid.UUID) -> Vehiculo:
    vehiculo = db.get(Vehiculo, vehiculo_id)  # con RLS, uno de otra agencia no existe
    if vehiculo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vehículo no encontrado")
    return vehiculo


@router.get("", response_model=list[VehiculoDueno] | list[VehiculoVendedor])
def listar(
    db: DB,
    usuario: UsuarioActual,
    estado: EstadoVehiculo | None = None,
    sucursal_id: uuid.UUID | None = None,
    tipo_vehiculo: TipoVehiculo | None = None,
    marca: Annotated[str | None, Query(max_length=60)] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
    desde: Annotated[int, Query(ge=0)] = 0,
):
    """Stock de la agencia. Sin filtro de estado no incluye los archivados (retirados)."""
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
        consulta = consulta.where(Vehiculo.marca.ilike(f"%{marca}%"))
    consulta = consulta.order_by(Vehiculo.creado_en.desc(), Vehiculo.id).offset(desde).limit(limite)
    return [para(usuario, v) for v in db.scalars(consulta)]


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
    db.commit()
    db.refresh(vehiculo)  # devuelve los valores como quedaron en la base
    # Pendiente (cuando exista Notificación): avisar al dueño si queda sin costo.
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

    # Las reglas que combinan campos se validan sobre el resultado final.
    resultado = {campo: getattr(vehiculo, campo) for campo in CAMPOS_DEL_MODELO}
    resultado.update(cambios)
    try:
        validar_reglas_vehiculo(resultado)
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error

    for campo, valor in cambios.items():
        setattr(vehiculo, campo, valor)
    db.commit()
    db.refresh(vehiculo)
    # Pendiente (cuando existan CambioPrecio y Notificación): registrar el cambio de
    # precio y avisar al dueño si lo hizo un vendedor.
    return para(usuario, vehiculo)


@router.delete("/{vehiculo_id}", status_code=status.HTTP_204_NO_CONTENT)
def archivar(vehiculo_id: uuid.UUID, db: DB, _: Dueno) -> None:
    """Archiva el vehículo (pasa a retirado). El borrado real llega con señas y ventas."""
    vehiculo = obtener_vehiculo(db, vehiculo_id)
    if vehiculo.estado in {EstadoVehiculo.SENADO, EstadoVehiculo.VENDIDO}:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Un vehículo {vehiculo.estado.value} no se puede archivar",
        )
    vehiculo.estado = EstadoVehiculo.RETIRADO
    db.commit()
