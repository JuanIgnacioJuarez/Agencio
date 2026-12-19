/**
 * Cliente de la API: todas las llamadas pasan por acá.
 *
 * - Suma el token de sesión (header Authorization).
 * - Convierte cualquier respuesta con error en un ErrorApi con un mensaje para mostrar.
 *   Qué hacer con un 401 o con un 403 de "cambiá la contraseña" se decide en un solo
 *   lugar (app/errores.ts), no en cada pantalla.
 */
import { leerToken } from '../sesion/token'

export const API_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/$/, '')

/** El backend lo manda en el header X-Motivo de un 403: no es un problema de permisos. */
export const MOTIVO_CAMBIAR_PASSWORD = 'cambiar_password'

export class ErrorApi extends Error {
  readonly status: number
  readonly motivo: string | null
  /** Errores de validación (422) por campo: {"email": "..."}. */
  readonly campos: Record<string, string>

  constructor(status: number, mensaje: string, motivo: string | null = null, campos = {}) {
    super(mensaje)
    this.name = 'ErrorApi'
    this.status = status
    this.motivo = motivo
    this.campos = campos
  }
}

type DetalleValidacion = { loc: (string | number)[]; msg: string }

const SIN_CONEXION = 'No se pudo conectar con Agencio. Revisá tu conexión y probá de nuevo.'

function mensajeDeValidacion(msg: string): string {
  // Pydantic antepone "Value error, " a los mensajes de los validadores propios.
  return msg.replace(/^Value error, /, '')
}

async function leerError(respuesta: Response): Promise<ErrorApi> {
  const motivo = respuesta.headers.get('X-Motivo')
  let detalle: unknown = null
  try {
    detalle = (await respuesta.json())?.detail
  } catch {
    // Sin cuerpo JSON (un proxy, un 502): queda el mensaje genérico.
  }
  if (typeof detalle === 'string') return new ErrorApi(respuesta.status, detalle, motivo)
  if (Array.isArray(detalle)) {
    const campos: Record<string, string> = {}
    for (const { loc, msg } of detalle as DetalleValidacion[]) {
      // loc es ["body", "email"]: el primer elemento dice dónde vino el dato.
      const campo = loc.slice(1).join('.') || 'datos'
      campos[campo] ??= mensajeDeValidacion(msg)
    }
    const primero = Object.values(campos)[0] ?? 'Revisá los datos'
    return new ErrorApi(respuesta.status, primero, motivo, campos)
  }
  const generico =
    respuesta.status >= 500
      ? 'Algo falló en Agencio. Probá de nuevo en un rato.'
      : `Error ${respuesta.status}`
  return new ErrorApi(respuesta.status, generico, motivo)
}

export type Opciones = {
  metodo?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  /** Se manda como JSON; un FormData (archivos) se manda tal cual. */
  cuerpo?: unknown
  /** Query string: los valores vacíos o undefined no se mandan. */
  params?: Record<string, string | number | boolean | null | undefined>
  senal?: AbortSignal
}

export async function api<T>(ruta: string, opciones: Opciones = {}): Promise<T> {
  const { metodo = 'GET', cuerpo, params, senal } = opciones
  const url = new URL(API_URL + ruta)
  for (const [clave, valor] of Object.entries(params ?? {})) {
    if (valor !== undefined && valor !== null && valor !== '') url.searchParams.set(clave, String(valor))
  }
  const headers: Record<string, string> = {}
  const token = leerToken()
  if (token) headers.Authorization = `Bearer ${token}`
  let body: BodyInit | undefined
  if (cuerpo instanceof FormData) body = cuerpo
  else if (cuerpo !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(cuerpo)
  }

  let respuesta: Response
  try {
    respuesta = await fetch(url, { method: metodo, headers, body, signal: senal })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ErrorApi(0, SIN_CONEXION)
  }
  if (!respuesta.ok) throw await leerError(respuesta)
  if (respuesta.status === 204) return undefined as T
  const tipo = respuesta.headers.get('Content-Type') ?? ''
  return (tipo.includes('application/json') ? await respuesta.json() : await respuesta.blob()) as T
}
