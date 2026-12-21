/**
 * Cómo se muestran los datos, igual que en el PDF del presupuesto. Los montos llegan de
 * la API como texto ("18500.00") y se formatean sin pasar por float, para no perder
 * centavos.
 */
import type { Moneda } from '../api/tipos'

function agrupar(entero: string): string {
  return entero.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}

/** "18500.00" en USD → "USD 18.500"; "1234.5" en ARS → "$ 1.234,50". */
export function plata(monto: string, moneda: Moneda): string {
  const negativo = monto.startsWith('-')
  const [entero, decimales = ''] = monto.replace('-', '').split('.')
  const centavos = decimales.padEnd(2, '0').slice(0, 2)
  const texto = agrupar(entero.replace(/^0+(?=\d)/, '')) + (centavos === '00' ? '' : `,${centavos}`)
  return `${negativo ? '-' : ''}${moneda === 'USD' ? 'USD' : '$'} ${texto}`
}

export function km(kilometros: number): string {
  return `${agrupar(String(kilometros))} km`
}

/**
 * Lee un monto como lo escribe una persona en Argentina y lo devuelve como la API lo
 * espera ("18500.50"), o null si no es un monto. "18.500" son dieciocho mil quinientos;
 * "18.500,50" y "18500,50" llevan centavos.
 */
export function leerMonto(texto: string): string | null {
  let limpio = texto.replace(/[\s$]|USD/gi, '')
  if (limpio === '') return null
  if (limpio.includes(',')) {
    limpio = limpio.replace(/\./g, '').replace(',', '.')
  } else if (/^\d{1,3}(\.\d{3})+$/.test(limpio)) {
    limpio = limpio.replace(/\./g, '')
  }
  if (!/^\d+(\.\d{1,2})?$/.test(limpio)) return null
  return limpio.replace(/^0+(?=\d)/, '')
}

/** Para volver a mostrar en un campo un monto de la API: "18500.00" → "18500". */
export function montoParaEditar(monto: string | null | undefined): string {
  if (!monto) return ''
  const [entero, decimales = ''] = monto.split('.')
  return /^0*$/.test(decimales) ? entero : `${entero},${decimales.padEnd(2, '0').slice(0, 2)}`
}

const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']

/** "2026-12-20T18:40:00Z" → "20 dic 2026" (en la hora de Argentina del navegador). */
export function fecha(iso: string): string {
  // Una fecha sola ("2026-12-01") es ese día acá: new Date() la tomaría a la medianoche
  // de Greenwich, que en Argentina es el día anterior.
  const soloDia = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso)
  const d = soloDia ? new Date(Number(soloDia[1]), Number(soloDia[2]) - 1, Number(soloDia[3])) : new Date(iso)
  return `${d.getDate()} ${MESES[d.getMonth()]} ${d.getFullYear()}`
}

const ETIQUETAS: Record<string, string> = {
  diesel: 'Diésel',
  gnc: 'GNC',
  hibrido: 'Híbrido',
  electrico: 'Eléctrico',
  automatica: 'Automática',
  coupe: 'Coupé',
  sedan: 'Sedán',
  suv: 'SUV',
  marron: 'Marrón',
  bordo: 'Bordó',
  senado: 'Señado',
  en_preparacion: 'En preparación',
  retirado: 'Archivado',
  consignacion: 'Consignación',
  a_liquidar: 'A liquidar',
  monto_fijo: 'Monto fijo',
  precio_pactado: 'Precio pactado',
}

/** El valor de un enum de la API ("en_preparacion") como se lee ("En preparación"). */
export function etiqueta(valor: string): string {
  return ETIQUETAS[valor] ?? valor.charAt(0).toUpperCase() + valor.slice(1).replace(/_/g, ' ')
}
