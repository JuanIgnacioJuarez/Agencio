import { MutationCache, QueryCache, QueryClient } from '@tanstack/react-query'
import { manejarErrorDeSesion, reintentar } from './errores'

/** Un 401 o un 403 de "cambiá la contraseña", venga de donde venga, pasa por acá. */
export function crearQueryClient(): QueryClient {
  const queryClient: QueryClient = new QueryClient({
    queryCache: new QueryCache({ onError: (error) => manejarErrorDeSesion(error, queryClient) }),
    mutationCache: new MutationCache({ onError: (error) => manejarErrorDeSesion(error, queryClient) }),
    defaultOptions: {
      queries: { retry: reintentar, refetchOnWindowFocus: false },
      mutations: { retry: false },
    },
  })
  return queryClient
}
