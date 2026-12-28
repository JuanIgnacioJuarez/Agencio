import type { DatosFila, FilaImportacion } from '../../../api/tipos'
import { CARROCERIAS, COLORES, COMBUSTIBLES } from '../../../api/vehiculos'
import { etiqueta, montoParaEditar } from '../../../ui/formato'
import { NOMBRES_CAMPOS, type Datos } from '../datosVehiculo'

export type Grupo = 'listas' | 'incompletas' | 'afuera' | 'cargadas'

export function grupoDe(f: FilaImportacion): Grupo {
  if (f.estado === 'importada') return 'cargadas'
  if (f.estado === 'descartada') return 'afuera'
  return f.lista ? 'listas' : 'incompletas'
}

export function nombreCampo(campo: string): string {
  return campo === 'moneda_costo' ? 'moneda del costo' : (NOMBRES_CAMPOS[campo] ?? campo)
}

export function nombreFila(f: FilaImportacion): string {
  const partes = [f.datos?.marca, f.datos?.modelo, f.datos?.anio].filter(Boolean)
  return partes.join(' ') || `Fila ${f.numero}`
}

type Opcion = { valor: string; texto: string }
const opciones = (valores: readonly string[]): Opcion[] => valores.map((valor) => ({ valor, texto: etiqueta(valor) }))
const MONEDAS: Opcion[] = [
  { valor: 'ARS', texto: 'Pesos' },
  { valor: 'USD', texto: 'Dólares' },
]
const MASIVOS: { campo: keyof DatosFila; opciones: Opcion[]; tipo?: string }[] = [
  { campo: 'moneda_precio', opciones: MONEDAS },
  { campo: 'moneda_costo', opciones: MONEDAS },
  { campo: 'combustible', opciones: opciones(COMBUSTIBLES) },
  { campo: 'transmision', opciones: opciones(['manual', 'automatica']) },
  { campo: 'carroceria', opciones: opciones(CARROCERIAS.auto), tipo: 'auto' },
  { campo: 'carroceria', opciones: opciones(CARROCERIAS.moto), tipo: 'moto' },
  { campo: 'color', opciones: opciones(COLORES) },
]

export type Faltante = { clave: string; campo: keyof DatosFila; nombre: string; opciones: Opcion[]; ids: string[] }

/** Lo que se puede completar de a muchas: qué campo falta y en qué filas. */
export function faltantes(filas: FilaImportacion[]): Faltante[] {
  return MASIVOS.map(({ campo, opciones, tipo }) => ({
    clave: campo + (tipo ?? ''),
    campo,
    nombre: nombreCampo(campo) + (tipo ? ` (${tipo}s)` : ''),
    opciones,
    ids: filas.filter((f) => f.faltan.includes(campo) && (!tipo || f.datos?.tipo_vehiculo === tipo)).map((f) => f.id),
  })).filter((f) => f.ids.length > 0)
}

/**
 * Los datos de la fila en el formulario del vehículo. Lo que falta queda vacío: acá no
 * valen los valores por defecto del alta, que harían pasar por cierto un "nafta" supuesto.
 */
export function paraFormulario(d: DatosFila, sucursalId: string): Datos {
  return {
    tipo_vehiculo: d.tipo_vehiculo ?? 'auto',
    marca: d.marca ?? '',
    modelo: d.modelo ?? '',
    version: d.version ?? '',
    anio: d.anio ? String(d.anio) : '',
    kilometraje: d.kilometraje == null ? '' : String(d.kilometraje),
    carroceria: d.carroceria ?? '',
    cilindrada: d.cilindrada ? String(d.cilindrada) : '',
    combustible: d.combustible ?? '',
    transmision: d.transmision ?? '',
    color: d.color ?? '',
    color_detalle: d.color_detalle ?? '',
    patente: d.patente ?? '',
    precio: montoParaEditar(d.precio == null ? null : String(d.precio)),
    moneda_precio: (d.moneda_precio ?? '') as Datos['moneda_precio'],
    recibe_permuta: d.recibe_permuta ?? false,
    origen: d.origen ?? 'compra',
    sucursal_id: d.sucursal_id ?? sucursalId,
    estado: 'en_preparacion',
    costo: montoParaEditar(d.costo == null ? null : String(d.costo)),
    moneda_costo: (d.moneda_costo ?? '') as Datos['moneda_costo'],
    descripcion: '',
  }
}
