import type { FieldValues, Path, UseFormSetError } from 'react-hook-form'
import { ErrorApi } from '../api/cliente'

/**
 * Pasa los errores de validación de la API (422) a los campos del formulario. Devuelve
 * el mensaje para el aviso de arriba si el error no es de ningún campo a la vista.
 */
export function erroresEnCampos<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  campos: readonly Path<T>[],
): string | null {
  if (!(error instanceof ErrorApi)) return error instanceof Error ? error.message : 'Algo salió mal'
  let alguno = false
  for (const [campo, mensaje] of Object.entries(error.campos)) {
    if ((campos as readonly string[]).includes(campo)) {
      setError(campo as Path<T>, { type: 'api', message: mensaje })
      alguno = true
    }
  }
  return alguno ? null : error.message
}

/** Un campo opcional vacío se manda como null: así la API lo borra en vez de guardar "". */
export function vacioANulo(valor: string | null | undefined): string | null {
  const limpio = valor?.trim() ?? ''
  return limpio === '' ? null : limpio
}

export const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
