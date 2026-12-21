import type { Cliente, ClienteCrear, ClienteEditar } from '../../api/tipos'
import { vacioANulo } from '../../ui/formulario'

export type DatosCliente = {
  nombre: string
  apellido: string
  dni: string
  telefono: string
  email: string
  notas: string
  /** Quién lo atiende. Solo lo cambia el dueño. */
  usuario_id: string
}

export const CAMPOS_CLIENTE = ['nombre', 'apellido', 'dni', 'telefono', 'email', 'notas', 'usuario_id'] as const

export function valoresCliente(c?: Cliente): DatosCliente {
  return {
    nombre: c?.nombre ?? '',
    apellido: c?.apellido ?? '',
    dni: c?.dni ?? '',
    telefono: c?.telefono ?? '',
    email: c?.email ?? '',
    notas: c?.notas ?? '',
    usuario_id: c?.usuario_id ?? '',
  }
}

export function clienteParaCrear(d: DatosCliente): ClienteCrear {
  return {
    nombre: d.nombre.trim(),
    apellido: d.apellido.trim(),
    dni: vacioANulo(d.dni),
    telefono: vacioANulo(d.telefono),
    email: vacioANulo(d.email),
    notas: vacioANulo(d.notas),
  }
}

/** Solo lo que cambió; quién lo atiende, solo si lo manda el dueño. */
export function clienteParaEditar(d: DatosCliente, cambiados: Partial<Record<keyof DatosCliente, unknown>>, esDueno: boolean): ClienteEditar {
  const todo: ClienteEditar = { ...clienteParaCrear(d), usuario_id: d.usuario_id || null }
  const cambios: ClienteEditar = {}
  for (const campo of CAMPOS_CLIENTE) {
    if (!cambiados[campo]) continue
    if (campo === 'usuario_id' && !esDueno) continue
    Object.assign(cambios, { [campo]: todo[campo] })
  }
  return cambios
}

export function nombreCompleto(c: Pick<Cliente, 'nombre' | 'apellido'>): string {
  return `${c.nombre} ${c.apellido}`
}

/** "30123456" → "30.123.456", como se lee un DNI. */
export function dniLegible(dni: string): string {
  return dni.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}
