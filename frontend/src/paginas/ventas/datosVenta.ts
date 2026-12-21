import type { Carroceria, Color, Combustible, DestinoPermuta, Moneda, TipoVehiculo, Transmision, VentaCrear } from '../../api/tipos'
import { leerMonto } from '../../ui/formato'
import { vacioANulo } from '../../ui/formulario'
import { entero } from '../stock/datosVehiculo'

/** El vehículo que entra en permuta, como se escribe en el formulario. */
export type DatosPermuta = {
  tipo_vehiculo: TipoVehiculo
  marca: string
  modelo: string
  version: string
  anio: string
  kilometraje: string
  combustible: Combustible
  transmision: Transmision
  carroceria: Carroceria | ''
  color: Color
  patente: string
  precio: string
  moneda_precio: Moneda
  estado: 'en_preparacion' | 'disponible'
}

export type LineaVenta = {
  tipo: 'contado' | 'transferencia' | 'financiado' | 'permuta'
  monto: string
  moneda: Moneda
  detalle: string
  /** Solo en la venta de un consignado, y solo el dueño: '' es "que decida después". */
  destino: DestinoPermuta | ''
  vehiculo: DatosPermuta
}

export type DatosVenta = {
  precio_final: string
  moneda: Moneda
  fecha: string
  usuario_id: string
  cotizacion_usd: string
  pagos: LineaVenta[]
}

export const TIPOS_PAGO_VENTA: { valor: LineaVenta['tipo']; texto: string }[] = [
  { valor: 'contado', texto: 'Efectivo' },
  { valor: 'transferencia', texto: 'Transferencia' },
  { valor: 'financiado', texto: 'Financiado' },
  { valor: 'permuta', texto: 'Permuta' },
]

export function permutaVacia(moneda: Moneda): DatosPermuta {
  return {
    tipo_vehiculo: 'auto',
    marca: '',
    modelo: '',
    version: '',
    anio: '',
    kilometraje: '',
    combustible: 'nafta',
    transmision: 'manual',
    carroceria: '',
    color: 'blanco',
    patente: '',
    precio: '',
    moneda_precio: moneda,
    estado: 'en_preparacion',
  }
}

export function lineaVacia(moneda: Moneda): LineaVenta {
  return { tipo: 'contado', monto: '', moneda, detalle: '', destino: '', vehiculo: permutaVacia(moneda) }
}

/** El vehículo de la permuta no viaja si queda para el consignante: no entra al stock. */
function llevaVehiculo(l: LineaVenta): boolean {
  return l.tipo === 'permuta' && l.destino !== 'consignante'
}

export function paraCrear(
  d: DatosVenta,
  ids: { vehiculo_id: string; cliente_id: string; presupuesto_id: string | null },
  esDueno: boolean,
): VentaCrear {
  return {
    ...ids,
    precio_final: leerMonto(d.precio_final),
    moneda: d.moneda,
    fecha: d.fecha || null,
    // El vendedor no puede asignar la venta a otro: no se manda.
    usuario_id: esDueno && d.usuario_id ? d.usuario_id : null,
    cotizacion_usd: leerMonto(d.cotizacion_usd),
    pagos: d.pagos.map((l) => ({
      tipo: l.tipo,
      monto: leerMonto(l.monto) ?? '',
      moneda: l.moneda,
      detalle: vacioANulo(l.detalle),
      destino: l.tipo === 'permuta' && l.destino ? l.destino : null,
      vehiculo: llevaVehiculo(l)
        ? {
            tipo_vehiculo: l.vehiculo.tipo_vehiculo,
            marca: l.vehiculo.marca.trim(),
            modelo: l.vehiculo.modelo.trim(),
            version: vacioANulo(l.vehiculo.version),
            anio: entero(l.vehiculo.anio),
            kilometraje: entero(l.vehiculo.kilometraje),
            combustible: l.vehiculo.combustible,
            transmision: l.vehiculo.transmision,
            carroceria: l.vehiculo.carroceria as Carroceria,
            color: l.vehiculo.color,
            patente: vacioANulo(l.vehiculo.patente),
            precio: leerMonto(l.vehiculo.precio) ?? '0',
            moneda_precio: l.vehiculo.moneda_precio,
            recibe_permuta: false,
            estado: l.vehiculo.estado,
          }
        : null,
    })),
  }
}

/** Hoy en Argentina como "2026-12-20", para el campo de fecha. */
export function hoyIso(dias = 0): string {
  const d = new Date()
  d.setDate(d.getDate() + dias)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
