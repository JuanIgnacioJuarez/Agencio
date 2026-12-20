import type { Rol } from '../api/tipos'

export type Seccion = {
  ruta: string
  nombre: string
  grupo: 'principal' | 'operacion' | 'agencia'
  /** Solo para el dueño: al vendedor ni le aparece (y el backend igual se lo niega). */
  soloDueno?: boolean
}

/**
 * Las secciones del panel. Las principales van en la barra de abajo del celular; el
 * resto, en "Más". En escritorio van todas en la columna de la izquierda.
 */
export const SECCIONES: Seccion[] = [
  { ruta: '/panel/stock', nombre: 'Stock', grupo: 'principal' },
  { ruta: '/panel/clientes', nombre: 'Clientes', grupo: 'principal' },
  { ruta: '/panel/presupuestos', nombre: 'Presupuestos', grupo: 'principal' },
  { ruta: '/panel/asistente', nombre: 'Asistente', grupo: 'principal' },
  { ruta: '/panel/ventas', nombre: 'Ventas y señas', grupo: 'operacion' },
  { ruta: '/panel/consignaciones', nombre: 'Consignaciones', grupo: 'operacion', soloDueno: true },
  { ruta: '/panel/textos', nombre: 'Textos', grupo: 'operacion' },
  { ruta: '/panel/notificaciones', nombre: 'Notificaciones', grupo: 'operacion' },
  { ruta: '/panel/metricas', nombre: 'Métricas', grupo: 'operacion', soloDueno: true },
  { ruta: '/panel/agencia', nombre: 'Datos y logo', grupo: 'agencia', soloDueno: true },
  { ruta: '/panel/sucursales', nombre: 'Sucursales', grupo: 'agencia', soloDueno: true },
  { ruta: '/panel/equipo', nombre: 'Equipo', grupo: 'agencia', soloDueno: true },
  { ruta: '/panel/uso-ia', nombre: 'Uso de IA', grupo: 'agencia', soloDueno: true },
]

export const GRUPOS = { operacion: 'Operación', agencia: 'Agencia' } as const

export function seccionesPara(rol: Rol | undefined): Seccion[] {
  return SECCIONES.filter((s) => !s.soloDueno || rol === 'dueno')
}

export const RUTA_MAS = '/panel/mas'
