import type { Notificacion, TipoNotificacion } from '../../api/tipos'

export const NOMBRE_AVISO: Record<TipoNotificacion, string> = {
  costo_pendiente: 'Falta el costo',
  cambio_precio: 'Cambio de precio',
  acuerdo_pendiente: 'Falta el acuerdo',
  permuta_pendiente: 'Permuta por decidir',
}

/**
 * Adónde lleva cada aviso: a donde se resuelve. Casi siempre es la ficha del vehículo
 * (ahí se ve que falta el costo o la venta con la permuta); el acuerdo, a cargarlo.
 */
export function destinoDeAviso(n: Notificacion): string | null {
  // Sin vehículo: el aviso de una importación, que vale por muchos.
  if (!n.vehiculo_id) {
    if (n.tipo === 'costo_pendiente') return '/panel/metricas'
    return n.tipo === 'acuerdo_pendiente' ? '/panel/consignaciones/nueva' : null
  }
  if (n.tipo === 'acuerdo_pendiente') return `/panel/consignaciones/nueva?vehiculo=${n.vehiculo_id}`
  return `/panel/stock/${n.vehiculo_id}`
}

/** El número del contador: más de 99 no entra en la banda. */
export function contador(n: number): string {
  return n > 99 ? '99+' : String(n)
}
