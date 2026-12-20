import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useSyncExternalStore } from 'react'
import { CLAVE_AGENCIA } from '../api/agencia'
import { api } from '../api/cliente'
import type { Agencia, Usuario } from '../api/tipos'
import { guardarToken, leerToken, suscribirToken } from './token'

export const CLAVE_YO = ['yo'] as const

export function useToken(): string | null {
  return useSyncExternalStore(suscribirToken, leerToken)
}

/** El usuario de la sesión. Mientras no hay token, no pregunta nada. */
export function useUsuario() {
  const token = useToken()
  return useQuery({
    queryKey: [...CLAVE_YO, token],
    queryFn: ({ signal }) => api<Usuario>('/auth/yo', { senal: signal }),
    enabled: token !== null,
    staleTime: 5 * 60_000,
  })
}

export function useAgencia() {
  const token = useToken()
  return useQuery({
    queryKey: [...CLAVE_AGENCIA, token],
    queryFn: ({ signal }) => api<Agencia>('/agencia', { senal: signal }),
    enabled: token !== null,
    staleTime: 10 * 60_000,
  })
}

export function useCerrarSesion() {
  const queryClient = useQueryClient()
  return () => {
    guardarToken(null)
    // Nada de lo que vio este usuario queda en memoria para el siguiente.
    queryClient.clear()
  }
}
