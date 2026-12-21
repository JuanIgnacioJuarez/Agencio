import type { AccionAsistente, Rol } from '../../api/tipos'

/** Lo que creó el asistente, como link para abrirlo. Lo que solo buscó no lleva link. */
export function enlaceDeAccion(a: AccionAsistente): { ruta: string; texto: string } | null {
  if (!a.ok || !a.creado_id) return null
  if (a.herramienta === 'crear_presupuesto') return { ruta: `/panel/presupuestos/${a.creado_id}`, texto: 'Ver el presupuesto' }
  if (a.herramienta === 'crear_cliente') return { ruta: `/panel/clientes/${a.creado_id}`, texto: 'Ver el cliente' }
  return null
}

/** Para arrancar sin pantalla en blanco: lo que más se le pide. Las métricas, solo al dueño. */
export function sugerencias(rol: Rol | undefined): string[] {
  const todas = [
    '¿Qué autos tenemos de menos de USD 10.000?',
    '¿Cómo es la financiación?',
    'Armale un presupuesto a un cliente',
  ]
  return rol === 'dueno' ? [...todas, '¿Cuánto ganamos este mes?'] : todas
}

/** El mismo tope que la API. */
export const MAX_MENSAJE = 2000
