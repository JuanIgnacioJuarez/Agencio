/** Métricas del negocio: solo el dueño. */
import { useQuery } from '@tanstack/react-query'
import { api } from './cliente'
import type { Metricas } from './tipos'

/** Sin fechas, la API toma los últimos 12 meses. */
export function useMetricas(periodo: { fecha_desde?: string; fecha_hasta?: string } = {}, activo = true) {
  return useQuery({
    queryKey: ['metricas', periodo],
    queryFn: ({ signal }) => api<Metricas>('/metricas', { params: periodo, senal: signal }),
    enabled: activo,
  })
}
