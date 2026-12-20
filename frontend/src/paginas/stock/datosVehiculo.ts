/** Del formulario del vehículo a lo que pide la API, y al revés. */
import type { FieldNamesMarkedBoolean } from 'react-hook-form'
import type { BorradorVehiculo, Moneda, Origen, TipoVehiculo, Vehiculo, VehiculoCrear, VehiculoEditar } from '../../api/tipos'
import { leerMonto, montoParaEditar } from '../../ui/formato'
import { vacioANulo } from '../../ui/formulario'

export type Datos = {
  tipo_vehiculo: TipoVehiculo
  marca: string
  modelo: string
  version: string
  anio: string
  kilometraje: string
  carroceria: string
  cilindrada: string
  combustible: string
  transmision: string
  color: string
  color_detalle: string
  patente: string
  precio: string
  moneda_precio: Moneda
  recibe_permuta: boolean
  origen: Origen
  sucursal_id: string
  estado: 'disponible' | 'en_preparacion'
  costo: string
  moneda_costo: Moneda
  descripcion: string
}

/** "98.000" o "98 000" → 98000. */
export function entero(texto: string): number {
  return Number(texto.replace(/[.\s]/g, ''))
}

export function esEntero(texto: string): boolean {
  return /^\d[\d.\s]*$/.test(texto.trim())
}

export function valoresIniciales(v: Vehiculo | undefined, sucursalPorDefecto: string): Datos {
  return {
    tipo_vehiculo: v?.tipo_vehiculo ?? 'auto',
    marca: v?.marca ?? '',
    modelo: v?.modelo ?? '',
    version: v?.version ?? '',
    anio: v ? String(v.anio) : '',
    kilometraje: v ? String(v.kilometraje) : '',
    carroceria: v?.carroceria ?? '',
    cilindrada: v?.cilindrada ? String(v.cilindrada) : '',
    combustible: v?.combustible ?? 'nafta',
    transmision: v?.transmision ?? 'manual',
    color: v?.color ?? '',
    color_detalle: v?.color_detalle ?? '',
    patente: v?.patente ?? '',
    precio: montoParaEditar(v?.precio),
    moneda_precio: v?.moneda_precio ?? 'USD',
    recibe_permuta: v?.recibe_permuta ?? false,
    origen: v?.origen ?? 'compra',
    sucursal_id: v?.sucursal_id ?? sucursalPorDefecto,
    estado: v?.estado === 'en_preparacion' ? 'en_preparacion' : 'disponible',
    costo: montoParaEditar(v?.costo),
    moneda_costo: v?.moneda_costo ?? v?.moneda_precio ?? 'USD',
    descripcion: v?.descripcion ?? '',
  }
}

/** Todos los campos, como los pide el alta. El costo solo si lo carga el dueño. */
export function paraCrear(d: Datos, esDueno: boolean): VehiculoCrear {
  const conCosto = esDueno && d.origen !== 'consignacion' && leerMonto(d.costo) !== null
  return {
    sucursal_id: d.sucursal_id,
    origen: d.origen,
    tipo_vehiculo: d.tipo_vehiculo,
    marca: d.marca.trim(),
    modelo: d.modelo.trim(),
    version: vacioANulo(d.version),
    anio: Number(d.anio),
    kilometraje: entero(d.kilometraje),
    combustible: d.combustible as VehiculoCrear['combustible'],
    transmision: d.transmision as VehiculoCrear['transmision'],
    carroceria: d.carroceria as VehiculoCrear['carroceria'],
    cilindrada: d.cilindrada.trim() ? entero(d.cilindrada) : null,
    color: d.color as VehiculoCrear['color'],
    color_detalle: vacioANulo(d.color_detalle),
    precio: leerMonto(d.precio)!,
    moneda_precio: d.moneda_precio,
    recibe_permuta: d.recibe_permuta,
    patente: vacioANulo(d.patente),
    descripcion: vacioANulo(d.descripcion),
    ...(esDueno ? { costo: conCosto ? leerMonto(d.costo) : null, moneda_costo: conCosto ? d.moneda_costo : null } : {}),
  }
}

/**
 * Solo lo que cambió: así un vendedor nunca manda el costo (la API se lo rechaza) y un
 * cambio de precio queda registrado solo cuando de verdad cambió.
 */
export function paraEditar(d: Datos, cambiados: Partial<FieldNamesMarkedBoolean<Datos>>, esDueno: boolean): VehiculoEditar {
  const completo = paraCrear(d, esDueno)
  const cambios: Record<string, unknown> = {}
  for (const campo of Object.keys(cambiados) as (keyof Datos)[]) {
    if (campo === 'sucursal_id') continue // la sucursal se cambia con un traslado, que queda registrado
    if (campo === 'estado') cambios.estado = d.estado
    else if (campo === 'costo' || campo === 'moneda_costo') continue
    else cambios[campo] = completo[campo as keyof VehiculoCrear]
  }
  // El precio y su moneda van juntos; el costo y la suya, también.
  if ('precio' in cambios || 'moneda_precio' in cambios) {
    cambios.precio = completo.precio
    cambios.moneda_precio = completo.moneda_precio
  }
  if (esDueno && (cambiados.costo || cambiados.moneda_costo || cambiados.origen)) {
    cambios.costo = completo.costo
    cambios.moneda_costo = completo.moneda_costo
  }
  return cambios as VehiculoEditar
}

/** Lo que la IA sacó del texto, encima de los valores por defecto. Lo que no dijo, queda. */
export function desdeBorrador(b: BorradorVehiculo, base: Datos): Datos {
  const d = { ...base }
  if (b.sucursal_id) d.sucursal_id = b.sucursal_id
  if (b.origen) d.origen = b.origen
  if (b.tipo_vehiculo) d.tipo_vehiculo = b.tipo_vehiculo
  if (b.marca) d.marca = b.marca
  if (b.modelo) d.modelo = b.modelo
  if (b.version) d.version = b.version
  if (b.anio !== null) d.anio = String(b.anio)
  if (b.kilometraje !== null) d.kilometraje = String(b.kilometraje)
  if (b.combustible) d.combustible = b.combustible
  if (b.transmision) d.transmision = b.transmision
  if (b.carroceria) d.carroceria = b.carroceria
  if (b.cilindrada !== null) d.cilindrada = String(b.cilindrada)
  if (b.color) d.color = b.color
  if (b.color_detalle) d.color_detalle = b.color_detalle
  if (b.precio) d.precio = montoParaEditar(b.precio)
  if (b.moneda_precio) d.moneda_precio = b.moneda_precio
  if (b.recibe_permuta !== null) d.recibe_permuta = b.recibe_permuta
  if (b.patente) d.patente = b.patente
  return d
}

/** Cómo se llama cada campo en el formulario, para decir qué falta completar. */
export const NOMBRES_CAMPOS: Record<string, string> = {
  sucursal_id: 'sucursal',
  origen: 'origen',
  tipo_vehiculo: 'tipo',
  marca: 'marca',
  modelo: 'modelo',
  anio: 'año',
  kilometraje: 'kilómetros',
  combustible: 'combustible',
  transmision: 'transmisión',
  carroceria: 'carrocería',
  cilindrada: 'cilindrada',
  color: 'color',
  precio: 'precio',
  moneda_precio: 'moneda del precio',
}
