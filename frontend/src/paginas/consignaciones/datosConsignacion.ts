import type { Consignacion, ConsignacionCambiar, Moneda, TipoAcuerdo } from '../../api/tipos'
import { leerMonto, plata } from '../../ui/formato'
import { centavos, deCentavos } from '../presupuestos/datosPresupuesto'

/** El formulario del alta y el del cambio: el alta usa la fecha, el cambio el motivo. */
export type DatosAcuerdo = { tipo_acuerdo: TipoAcuerdo; valor_acuerdo: string; moneda: Moneda; fecha_inicio: string; motivo: string }

export const TIPOS_ACUERDO: { valor: TipoAcuerdo; texto: string; ayuda: string }[] = [
  { valor: 'porcentaje', texto: 'Porcentaje', ayuda: 'La agencia se queda con un porcentaje del precio de venta.' },
  { valor: 'monto_fijo', texto: 'Monto fijo', ayuda: 'La agencia se queda con un monto fijo, se venda al precio que se venda.' },
  { valor: 'precio_pactado', texto: 'Precio pactado', ayuda: 'El consignante recibe un monto acordado; lo que se venda por encima es de la agencia.' },
]

/** Lo que viaja a la API: un porcentaje no lleva moneda. */
export function paraAcuerdo(d: DatosAcuerdo): Omit<ConsignacionCambiar, 'motivo'> {
  return {
    tipo_acuerdo: d.tipo_acuerdo,
    valor_acuerdo: leerMonto(d.valor_acuerdo) ?? '',
    moneda: d.tipo_acuerdo === 'porcentaje' ? null : d.moneda,
  }
}

/** "10 % para la agencia", "USD 800 para la agencia", "USD 9.000 para el consignante". */
export function textoAcuerdo(a: { tipo_acuerdo: TipoAcuerdo; valor_acuerdo: string; moneda?: Moneda | null }): string {
  if (a.tipo_acuerdo === 'porcentaje') return `${Number(a.valor_acuerdo).toLocaleString('es-AR')} % para la agencia`
  const monto = plata(a.valor_acuerdo, a.moneda ?? 'ARS')
  return a.tipo_acuerdo === 'monto_fijo' ? `${monto} para la agencia` : `${monto} para el consignante`
}

/**
 * Cuánto le quedaría al consignante si se vende al precio publicado, para ver el acuerdo
 * antes de guardarlo. Es solo una guía: la cuenta de verdad la hace la API con la venta.
 * Con monedas distintas no se calcula.
 */
export function alConsignante(d: DatosAcuerdo, precio: string, monedaPrecio: Moneda): string | null {
  const valor = leerMonto(d.valor_acuerdo)
  if (valor === null) return null
  const total = centavos(precio)
  if (d.tipo_acuerdo === 'porcentaje') {
    // Redondeo al centavo, como la API: la parte de la agencia se redondea y el resto es del consignante.
    const agencia = (total * centavos(valor) + 5000n) / 10000n
    return deCentavos(total - agencia)
  }
  if (d.moneda !== monedaPrecio) return null
  return d.tipo_acuerdo === 'monto_fijo' ? deCentavos(total - centavos(valor)) : deCentavos(centavos(valor))
}

/** La deuda con cada consignante, por moneda: suma lo que hay para liquidar. */
export function deudaPorConsignante(lista: Consignacion[]) {
  const deudas = new Map<string, { id: string; nombre: string; montos: Map<Moneda, bigint>; pendientes: number }>()
  for (const c of lista) {
    const d = deudas.get(c.consignante_id) ?? { id: c.consignante_id, nombre: c.consignante_nombre, montos: new Map(), pendientes: 0 }
    if (c.a_liquidar && c.moneda_a_liquidar) {
      d.montos.set(c.moneda_a_liquidar, (d.montos.get(c.moneda_a_liquidar) ?? 0n) + centavos(c.a_liquidar))
    } else {
      d.pendientes += 1
    }
    deudas.set(c.consignante_id, d)
  }
  return [...deudas.values()]
    .map((d) => ({ ...d, montos: [...d.montos].map(([moneda, c]) => plata(deCentavos(c), moneda)) }))
    .sort((a, b) => a.nombre.localeCompare(b.nombre))
}

/** El estado que se muestra: una vendida es "a liquidar" hasta que se le paga al consignante. */
export function estadoConsignacion(c: Consignacion) {
  if (c.estado !== 'vendida') return c.estado
  return c.liquidado ? 'liquidada' : 'a_liquidar'
}
