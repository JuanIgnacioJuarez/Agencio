import type { Monto } from '../../api/tipos'
import { plata } from '../../ui/formato'
import { hoyIso } from '../ventas/datosVenta'

export type Periodo = { valor: string; texto: string; fechas: () => { fecha_desde?: string; fecha_hasta?: string } }

function primeroDelMes(delta = 0): Date {
  const d = new Date()
  return new Date(d.getFullYear(), d.getMonth() + delta, 1)
}

function iso(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/** Los períodos que se eligen. Sin fechas, la API toma los últimos 12 meses. */
export const PERIODOS: Periodo[] = [
  { valor: '', texto: 'Últimos 12 meses', fechas: () => ({}) },
  { valor: 'mes', texto: 'Este mes', fechas: () => ({ fecha_desde: iso(primeroDelMes()), fecha_hasta: hoyIso() }) },
  {
    valor: 'mes-pasado',
    texto: 'Mes pasado',
    fechas: () => {
      const fin = primeroDelMes()
      fin.setDate(0) // el último día del mes anterior
      return { fecha_desde: iso(primeroDelMes(-1)), fecha_hasta: iso(fin) }
    },
  },
  { valor: 'anio', texto: 'Este año', fechas: () => ({ fecha_desde: `${new Date().getFullYear()}-01-01`, fecha_hasta: hoyIso() }) },
]

/** Cada moneda por separado: nunca se suman pesos con dólares. Sin montos, una raya. */
export function montos(lista: Monto[]): string {
  return lista.length === 0 ? '—' : lista.map((m) => plata(m.monto, m.moneda)).join(' + ')
}

const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']

/** "2026-12" → "dic 2026". */
export function nombreMes(mes: string): string {
  const [anio, numero] = mes.split('-')
  return `${MESES[Number(numero) - 1]} ${anio}`
}

/** "45.50" → "46 días"; sin dato, una raya. */
export function dias(valor: string | null | undefined): string {
  if (valor === null || valor === undefined) return '—'
  const n = Math.round(Number(valor))
  return n === 1 ? '1 día' : `${n} días`
}

/** El ancho de una barra, en porcentaje del máximo. Una barra con algo nunca queda invisible. */
export function ancho(valor: number, maximo: number): number {
  if (maximo <= 0 || valor <= 0) return 0
  return Math.max(4, Math.round((valor / maximo) * 100))
}
