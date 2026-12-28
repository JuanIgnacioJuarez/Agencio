"""Importar el stock desde un Excel (docs/decisiones.md). Solo el dueño: trae costos.

1. POST /importaciones: lee el archivo, reconoce las columnas y guarda las filas.
2. POST /importaciones/{id}/interpretar: interpreta la tanda que sigue. El frontend lo
   llama hasta que no quedan pendientes: así hay progreso, ningún pedido dura minutos y,
   si se corta, se sigue desde donde quedó.
3. PATCH /importaciones/{id}/filas: el dueño corrige o completa, de a una o de a muchas.
4. POST /importaciones/{id}/confirmar: carga las que están listas, todas o ninguna.

Nada toca el stock hasta el paso 4.
"""

import re
import uuid
from collections import Counter
from datetime import date
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from pydantic import ValidationError
from sqlalchemy import func, select

from app.api.deps import DB, Dueno
from app.api.equipo import obtener_sucursal
from app.api.ia import OBLIGATORIOS, ClienteIA, error_http
from app.api.notificaciones import avisar_importacion
from app.core.fechas import hoy
from app.db.texto import sin_tildes
from app.ia.importacion import (
    LOTE,
    CampoColumna,
    CeldaOriginal,
    completar,
    interpretar_filas,
    reconocer_columnas,
)
from app.ia.llamada import ErrorIA
from app.models import FilaImportacion, Importacion, Sucursal, Vehiculo
from app.models.enums import (
    CARROCERIAS_AUTO,
    CARROCERIAS_MOTO,
    EstadoFilaImportacion,
    EstadoVehiculo,
    Moneda,
    Origen,
    TipoVehiculo,
)
from app.planillas import MAX_BYTES, MAX_FILAS, PlanillaInvalida, leer_planilla
from app.schemas.importacion import (
    Avance,
    CambioFilas,
    CeldaSalida,
    ColumnaSalida,
    Confirmacion,
    DatosFila,
    FilaSalida,
    ImportacionResumen,
    ImportacionSalida,
    ResultadoImportacion,
)
from app.schemas.vehiculo import VehiculoCrear

router = APIRouter(prefix="/importaciones", tags=["importación de stock"])

Estado = EstadoFilaImportacion
_FUERA_DEL_STOCK = {EstadoVehiculo.VENDIDO, EstadoVehiculo.RETIRADO}
_VENDIDO = re.compile(r"\b(vendid[oa]|entregad[oa])\b", re.I)
_SENADO = re.compile(r"\b(se[ñn]ad[oa]|reservad[oa])\b", re.I)
_DEL_VEHICULO = {
    CampoColumna.VEHICULO,
    CampoColumna.MARCA,
    CampoColumna.MODELO,
    CampoColumna.VERSION,
}


def _obtener(db: DB, importacion_id: uuid.UUID, *, bloquear: bool = False) -> Importacion:
    consulta = select(Importacion).where(Importacion.id == importacion_id)
    # Dos "confirmar" a la vez cargarían todo dos veces: el segundo espera al primero.
    importacion = db.scalar(consulta.with_for_update() if bloquear else consulta)
    if importacion is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Importación no encontrada")
    return importacion


def _filas(db: DB, importacion_id: uuid.UUID, *condiciones) -> list[FilaImportacion]:
    return list(
        db.scalars(
            select(FilaImportacion)
            .where(FilaImportacion.importacion_id == importacion_id, *condiciones)
            .order_by(FilaImportacion.numero)
        )
    )


# --- Qué le falta a cada fila -------------------------------------------------------------


def _faltan(datos: DatosFila) -> list[str]:
    faltan = [c for c in OBLIGATORIOS if getattr(datos, c) is None]
    if datos.tipo_vehiculo == TipoVehiculo.MOTO and datos.cilindrada is None:
        faltan.append("cilindrada")
    if datos.costo is not None and datos.moneda_costo is None:
        faltan.append("moneda_costo")
    return faltan


def _gemelo(v: DatosFila | Vehiculo) -> tuple:
    return (sin_tildes(v.marca or ""), sin_tildes(v.modelo or ""), v.anio, v.kilometraje)


def _revisar(db: DB, filas: list[FilaImportacion]) -> list[FilaSalida]:
    """Cada fila con lo que le falta y si está repetida, contra el stock y entre sí.

    Se calcula al leer, no se guarda: el stock puede cambiar entre un día y otro.
    """
    en_stock = db.scalars(select(Vehiculo).where(Vehiculo.estado.not_in(_FUERA_DEL_STOCK))).all()
    patentes_stock = {v.patente for v in en_stock if v.patente}
    gemelos_stock = {_gemelo(v) for v in en_stock if v.kilometraje}
    datos = {f.id: DatosFila.model_validate(f.datos) for f in filas if f.datos}
    en_juego = [datos[f.id] for f in filas if f.estado == Estado.EN_REVISION and f.id in datos]
    patentes = Counter(d.patente for d in en_juego if d.patente)

    salida = []
    for f in filas:
        d = datos.get(f.id)
        faltan, repetida, avisos = [], None, list(f.avisos)
        if d and f.estado == Estado.EN_REVISION:
            faltan = _faltan(d)
            if d.patente and d.patente in patentes_stock:
                repetida = f"Ya hay un vehículo con la patente {d.patente} en el stock"
            elif d.patente and patentes[d.patente] > 1:
                repetida = f"La patente {d.patente} está en más de una fila"
            # Sin patente no se puede saber: puede ser el mismo o uno idéntico. Solo se avisa.
            elif not d.patente and d.kilometraje and _gemelo(d) in gemelos_stock:
                avisos.append("Ya hay uno igual en el stock (marca, modelo, año y kilometraje)")
        salida.append(
            FilaSalida(
                id=f.id,
                numero=f.numero,
                estado=f.estado,
                original=[CeldaSalida(titulo=c["titulo"], valor=c["valor"]) for c in f.original],
                datos=d,
                faltan=faltan,
                repetida=repetida,
                avisos=avisos,
                lista=f.estado == Estado.EN_REVISION and not faltan and repetida is None,
            )
        )
    return salida


def _resumen(importacion: Importacion, estados: Counter) -> dict:
    return {
        "id": importacion.id,
        "archivo": importacion.archivo,
        "creado_en": importacion.creado_en,
        "total": estados.total(),
        "pendientes": estados[Estado.PENDIENTE],
        "en_revision": estados[Estado.EN_REVISION],
        "importadas": estados[Estado.IMPORTADA],
    }


def _salida(db: DB, importacion: Importacion) -> ImportacionSalida:
    filas = _filas(db, importacion.id)
    return ImportacionSalida(
        **_resumen(importacion, Counter(f.estado for f in filas)),
        sucursal_id=importacion.sucursal_id,
        columnas=[ColumnaSalida(**c) for c in importacion.columnas],
        avisos=importacion.avisos,
        filas=_revisar(db, filas),
    )


# --- Subir ---------------------------------------------------------------------------------


@router.post("", response_model=ImportacionSalida, status_code=status.HTTP_201_CREATED)
def subir(
    db: DB,
    dueno: Dueno,
    cliente: ClienteIA,
    archivo: Annotated[UploadFile, File(description="Excel (.xlsx) o CSV, hasta 5 MB")],
    sucursal_id: Annotated[uuid.UUID, Form()],
):
    obtener_sucursal(db, sucursal_id)
    contenido = archivo.file.read(MAX_BYTES + 1)
    if len(contenido) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "El archivo pesa más de 5 MB")
    try:
        planilla = leer_planilla(contenido)
    except PlanillaInvalida as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    try:
        lectura = reconocer_columnas(cliente=cliente, db=db, usuario=dueno, filas=planilla.filas)
    except ErrorIA as error:
        raise error_http(error) from error

    if not any(c.campo in _DEL_VEHICULO for c in lectura.columnas):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "No encontramos una columna con los vehículos (marca, modelo). ¿Es el archivo de"
            " stock?",
        )
    # Los títulos salen del archivo, no de lo que repitió la IA.
    titulos = next((f for f in planilla.filas if f.numero == lectura.fila_titulos), None)
    columnas = [
        (c.indice, titulos.celda(c.indice) if titulos else "", c.campo) for c in lectura.columnas
    ]
    # Lo que no es del vehículo (titular, teléfono) no se guarda en ningún lado.
    utiles = [c for c in columnas if c[2] != CampoColumna.IGNORAR]
    filas = []
    for fila in planilla.filas:
        if titulos and fila.numero <= titulos.numero:
            continue
        original = [
            {"titulo": titulo, "campo": campo.value, "valor": fila.celda(indice)}
            for indice, titulo, campo in utiles
            if fila.celda(indice)
        ]
        # Una fila sin ningún dato de qué vehículo es: un total, una nota al pie.
        if any(c["campo"] in _DEL_VEHICULO for c in original):
            filas.append((fila.numero, original))
    if not filas:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "El archivo no tiene vehículos para cargar"
        )
    if len(filas) > MAX_FILAS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"El archivo tiene más de {MAX_FILAS} vehículos. Dividilo en partes",
        )

    importacion = Importacion(
        agencia_id=dueno.agencia_id,
        usuario_id=dueno.id,
        sucursal_id=sucursal_id,
        archivo=(archivo.filename or "planilla")[-200:],
        columnas=[{"titulo": t, "campo": c.value} for _, t, c in columnas],
        moneda_precio=lectura.moneda_precio or None,
        moneda_costo=lectura.moneda_costo or None,
        avisos=planilla.avisos,
    )
    db.add(importacion)
    db.flush()
    db.add_all(
        FilaImportacion(
            agencia_id=dueno.agencia_id,
            importacion_id=importacion.id,
            numero=numero,
            original=original,
        )
        for numero, original in filas
    )
    db.commit()
    db.refresh(importacion)
    return _salida(db, importacion)


# --- Interpretar ---------------------------------------------------------------------------


def _sucursales(db: DB) -> dict[str, uuid.UUID]:
    return {sin_tildes(s.nombre): s.id for s in db.scalars(select(Sucursal))}


def _guardar_interpretacion(
    fila: FilaImportacion,
    leida,
    importacion: Importacion,
    sucursales: dict[str, uuid.UUID],
    dia: date,
) -> None:
    celdas = [CeldaOriginal(**c) for c in fila.original]
    datos, avisos = completar(
        celdas,
        leida,
        importacion.moneda_precio and Moneda(importacion.moneda_precio),
        importacion.moneda_costo and Moneda(importacion.moneda_costo),
        dia,
    )
    por_campo = {c.campo: c.valor for c in celdas}
    datos["sucursal_id"] = importacion.sucursal_id
    if nombre := por_campo.get(CampoColumna.SUCURSAL):
        if hallada := sucursales.get(sin_tildes(nombre.strip())):
            datos["sucursal_id"] = hallada
        else:
            avisos.append(f"No hay una sucursal «{nombre}»: va a la que elegiste")

    fila.estado = Estado.EN_REVISION
    # Muchas veces no hay columna de estado y "VENDIDO" está escrito en las notas.
    notas = [
        c.valor for c in celdas if c.campo in (CampoColumna.ESTADO, CampoColumna.OBSERVACIONES)
    ]
    vendido = next((n for n in notas if _VENDIDO.search(n)), None)
    if leida is not None and not leida.es_vehiculo:
        fila.estado = Estado.DESCARTADA
        avisos = ["No parece un vehículo"]
    elif vendido:
        fila.estado = Estado.DESCARTADA
        avisos.insert(0, f"La planilla dice «{vendido}»")
    elif any(_SENADO.search(n) for n in notas):
        avisos.append("La planilla dice que está señado: después de cargarlo, registrá la seña")
    fila.datos = DatosFila.model_validate(datos).model_dump(mode="json")
    fila.avisos = avisos


@router.post("/{importacion_id}/interpretar", response_model=Avance)
def interpretar(importacion_id: uuid.UUID, db: DB, dueno: Dueno, cliente: ClienteIA):
    """Interpreta la tanda que sigue. Sin pendientes no hace nada (ni gasta)."""
    importacion = _obtener(db, importacion_id)
    pendiente = FilaImportacion.estado == Estado.PENDIENTE
    tanda = _filas(db, importacion_id, pendiente)[:LOTE]
    if tanda:
        try:
            leidas = interpretar_filas(
                cliente=cliente,
                db=db,
                usuario=dueno,
                filas={f.numero: [CeldaOriginal(**c) for c in f.original] for f in tanda},
            )
        except ErrorIA as error:
            raise error_http(error) from error
        sucursales, dia = _sucursales(db), hoy()
        # Se vuelven a leer, con candado: mientras contestaba la IA, otra pestaña pudo
        # haber interpretado estas mismas filas y el dueño haberlas corregido.
        ids = [f.id for f in tanda]
        for fila in db.scalars(
            select(FilaImportacion)
            .where(FilaImportacion.id.in_(ids), pendiente)
            .with_for_update()
            .execution_options(populate_existing=True)
        ):
            _guardar_interpretacion(fila, leidas.get(fila.numero), importacion, sucursales, dia)
        db.commit()
    cuenta = Counter(
        db.scalars(
            select(FilaImportacion.estado).where(FilaImportacion.importacion_id == importacion_id)
        )
    )
    return Avance(total=cuenta.total(), pendientes=cuenta[Estado.PENDIENTE])


# --- Revisar -------------------------------------------------------------------------------


@router.get("", response_model=list[ImportacionResumen])
def listar(db: DB, _: Dueno):
    """Las que quedaron a medio revisar, la más nueva primero."""
    estados: dict[uuid.UUID, Counter] = {}
    for importacion_id, estado, cantidad in db.execute(
        select(FilaImportacion.importacion_id, FilaImportacion.estado, func.count()).group_by(
            FilaImportacion.importacion_id, FilaImportacion.estado
        )
    ):
        estados.setdefault(importacion_id, Counter())[estado] = cantidad
    abiertas = [i for i, c in estados.items() if c[Estado.PENDIENTE] or c[Estado.EN_REVISION]]
    importaciones = db.scalars(
        select(Importacion)
        .where(Importacion.id.in_(abiertas))
        .order_by(Importacion.creado_en.desc())
    )
    return [ImportacionResumen(**_resumen(i, estados[i.id])) for i in importaciones]


@router.get("/{importacion_id}", response_model=ImportacionSalida)
def ver(importacion_id: uuid.UUID, db: DB, _: Dueno):
    return _salida(db, _obtener(db, importacion_id))


def _aplicar(datos: DatosFila, cambios: dict) -> DatosFila:
    nuevo = datos.model_copy(update=cambios)
    # Al cambiar el tipo, la carrocería y la cilindrada de antes dejan de valer.
    validas = CARROCERIAS_MOTO if nuevo.tipo_vehiculo == TipoVehiculo.MOTO else CARROCERIAS_AUTO
    if nuevo.carroceria not in validas:
        nuevo.carroceria = None
    if nuevo.tipo_vehiculo == TipoVehiculo.AUTO:
        nuevo.cilindrada = None
    if nuevo.origen == Origen.CONSIGNACION or nuevo.costo is None:
        nuevo.costo = nuevo.moneda_costo = None
    return nuevo


@router.patch("/{importacion_id}/filas", response_model=ImportacionSalida)
def cambiar_filas(importacion_id: uuid.UUID, cambio: CambioFilas, db: DB, _: Dueno):
    importacion = _obtener(db, importacion_id, bloquear=True)
    filas = _filas(
        db,
        importacion_id,
        FilaImportacion.id.in_(cambio.ids),
        FilaImportacion.estado.in_([Estado.EN_REVISION, Estado.DESCARTADA]),
    )
    if len(filas) != len(set(cambio.ids)):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Alguna de esas filas ya se cargó o todavía no se leyó"
        )
    cambios = {}
    if cambio.datos:
        cambios = {c: getattr(cambio.datos, c) for c in cambio.datos.model_fields_set}
        if cambios.get("sucursal_id"):
            obtener_sucursal(db, cambios["sucursal_id"])
    for fila in filas:
        if cambios:
            datos = _aplicar(DatosFila.model_validate(fila.datos), cambios)
            fila.datos = datos.model_dump(mode="json")
            # El dueño ya la miró: los avisos de la lectura cumplieron.
            fila.avisos = []
        if cambio.descartar is not None:
            fila.estado = Estado.DESCARTADA if cambio.descartar else Estado.EN_REVISION
    db.commit()
    return _salida(db, importacion)


# --- Confirmar -----------------------------------------------------------------------------


@router.post("/{importacion_id}/confirmar", response_model=ResultadoImportacion)
def confirmar(importacion_id: uuid.UUID, datos: Confirmacion, db: DB, dueno: Dueno):
    """Carga las filas listas. Las que tienen algo pendiente siguen en revisión."""
    _obtener(db, importacion_id, bloquear=True)
    filas = _filas(db, importacion_id)
    if any(f.estado == Estado.PENDIENTE for f in filas):
        raise HTTPException(status.HTTP_409_CONFLICT, "Todavía se está leyendo el archivo")
    listas = {f.id for f in _revisar(db, filas) if f.lista}
    if not listas:
        raise HTTPException(status.HTTP_409_CONFLICT, "No hay vehículos listos para cargar")
    vehiculos = []
    for fila in filas:
        if fila.id not in listas:
            continue
        try:
            alta = VehiculoCrear.model_validate(
                {c: v for c, v in fila.datos.items() if v is not None}
            )
        except ValidationError as error:  # no debería pasar: _revisar ya controló lo mismo
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"Revisá la fila {fila.numero}: {error.errors()[0]['msg']}",
            ) from error
        vehiculos.append(
            Vehiculo(agencia_id=dueno.agencia_id, estado=datos.estado, **alta.model_dump())
        )
        fila.estado = Estado.IMPORTADA
    db.add_all(vehiculos)
    db.flush()
    avisar_importacion(db, dueno, vehiculos)
    quedan = sum(f.estado == Estado.EN_REVISION for f in filas)
    db.commit()
    return ResultadoImportacion(cargados=len(vehiculos), quedan=quedan)


@router.delete("/{importacion_id}", status_code=status.HTTP_204_NO_CONTENT)
def borrar(importacion_id: uuid.UUID, db: DB, _: Dueno) -> None:
    """Borra la revisión. Los vehículos que ya se cargaron quedan en el stock."""
    db.delete(_obtener(db, importacion_id))
    db.commit()
