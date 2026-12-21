/** Los avisos de cada usuario: costo pendiente, cambio de precio, acuerdo o permuta por decidir. */
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './cliente'
import type { Notificacion, ResumenNotificaciones } from './tipos'

export const POR_PAGINA = 30
/** Cada cuánto se vuelve a mirar el contador, por si un vendedor cambió un precio. */
const CADA = 60_000

export function useResumenAvisos() {
  return useQuery({
    queryKey: ['notificaciones', 'resumen'],
    queryFn: ({ signal }) => api<ResumenNotificaciones>('/notificaciones/resumen', { senal: signal }),
    refetchInterval: CADA,
  })
}

export function useAvisos(soloNoLeidas = false) {
  return useInfiniteQuery({
    queryKey: ['notificaciones', 'lista', soloNoLeidas],
    queryFn: ({ pageParam, signal }) =>
      api<Notificacion[]>('/notificaciones', {
        params: { solo_no_leidas: soloNoLeidas || undefined, limite: POR_PAGINA, desde: pageParam },
        senal: signal,
      }),
    initialPageParam: 0,
    getNextPageParam: (ultima, todas) => (ultima.length < POR_PAGINA ? undefined : todas.length * POR_PAGINA),
  })
}

function useAlGuardar() {
  const queryClient = useQueryClient()
  return () => void queryClient.invalidateQueries({ queryKey: ['notificaciones'] })
}

export function useMarcarLeida() {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (id: string) => api<void>(`/notificaciones/${id}/leida`, { metodo: 'POST' }),
    onSuccess: alGuardar,
  })
}

export function useMarcarTodas() {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: () => api<void>('/notificaciones/leidas', { metodo: 'POST' }),
    onSuccess: alGuardar,
  })
}
