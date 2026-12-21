import type { Moneda, PresupuestoCrear, TipoPago } from '../../api/tipos'
import { leerMonto } from '../../ui/formato'
import { vacioANulo } from '../../ui/formulario'

export type LineaPago = { tipo: Exclude<TipoPago, 'sena'>; monto: string; moneda: Moneda; detalle: string }

export type DatosPresupuesto = {
  precio: string
  moneda: Moneda
  validez_dias: string
  detallarPagos: boolean
  pagos: LineaPago[]
  cotizacion_usd: string
  observaciones: string
}

/** La seña no se elige: si el vehículo está señado por este cliente, la suma la API. */
export const TIPOS_PAGO: { valor: LineaPago['tipo']; texto: string }[] = [
  { valor: 'contado', texto: 'Contado' },
  { valor: 'transferencia', texto: 'Transferencia' },
  { valor: 'financiado', texto: 'Financiado' },
  { valor: 'permuta', texto: 'Permuta' },
]

export function paraCrear(d: DatosPresupuesto, vehiculoId: string, clienteId: string): PresupuestoCrear {
  return {
    vehiculo_id: vehiculoId,
    cliente_id: clienteId,
    precio: leerMonto(d.precio),
    moneda: d.moneda,
    validez_dias: Number(d.validez_dias),
    observaciones: vacioANulo(d.observaciones),
    pagos: d.detallarPagos
      ? d.pagos.map((p) => ({ tipo: p.tipo, monto: leerMonto(p.monto) ?? '', moneda: p.moneda, detalle: vacioANulo(p.detalle) }))
      : [],
    cotizacion_usd: leerMonto(d.cotizacion_usd),
  }
}

/** "8500000.5" → 850000050n: se suma en centavos enteros, nunca con decimales de punto flotante. */
export function centavos(monto: string): bigint {
  const [entero, decimales = ''] = monto.split('.')
  return BigInt(entero) * 100n + BigInt(decimales.padEnd(2, '0').slice(0, 2))
}

/** 850000050n → "8500000.50", para mostrarlo con `plata`. */
export function deCentavos(c: bigint): string {
  const signo = c < 0n ? '-' : ''
  const abs = c < 0n ? -c : c
  return `${signo}${abs / 100n}.${String(abs % 100n).padStart(2, '0')}`
}

/**
 * Cuánto falta para cubrir el precio con las líneas cargadas. Solo se calcula si todo
 * está en la moneda del precio: con pesos y dólares mezclados, la cuenta la hace la API
 * con la cotización.
 */
export function diferencia(precio: string, moneda: Moneda, pagos: { monto: string; moneda: Moneda }[]): bigint | null {
  const total = leerMonto(precio)
  if (total === null || pagos.some((p) => p.moneda !== moneda)) return null
  let suma = 0n
  for (const p of pagos) {
    const monto = leerMonto(p.monto)
    if (monto === null) return null
    suma += centavos(monto)
  }
  return centavos(total) - suma
}
