/**
 * Qué hacer con los errores de la API que no son de una pantalla sino de la sesión.
 * Se engancha en el QueryClient: corre para cualquier consulta o guardado que falle.
 */
import type { QueryClient } from '@tanstack/react-query'
import { ErrorApi, MOTIVO_CAMBIAR_PASSWORD } from '../api/cliente'
import { CLAVE_YO } from '../sesion/sesion'
import { guardarToken } from '../sesion/token'

export function manejarErrorDeSesion(error: unknown, queryClient: QueryClient): void {
  if (!(error instanceof ErrorApi)) return
  if (error.status === 401) {
    // Sesión vencida o usuario desactivado: sin token, las rutas del panel llevan al
    // login (RequiereSesion) y desde ahí se vuelve a donde estaba.
    guardarToken(null)
    queryClient.clear()
  } else if (error.status === 403 && error.motivo === MOTIVO_CAMBIAR_PASSWORD) {
    // Se vuelve a pedir el usuario: llega con debe_cambiar_password y RequiereSesion
    // lleva a esa pantalla.
    void queryClient.invalidateQueries({ queryKey: CLAVE_YO })
  }
}

/** Reintentar tiene sentido si falló la red o el servidor, no si la API dijo que no. */
export function reintentar(intentos: number, error: unknown): boolean {
  if (error instanceof ErrorApi && error.status >= 400 && error.status < 500) return false
  return intentos < 2
}
