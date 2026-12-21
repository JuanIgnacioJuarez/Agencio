/** Consultas y guardados de señas y ventas. */
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './cliente'
import type { DestinoPermuta, EstadoSena, EstadoVenta, Sena, SenaCrear, Venta, VentaCrear } from './tipos'

export const POR_PAGINA = 30

/**
 * Una seña o una venta cambia el estado del vehículo, cierra presupuestos y puede dar de
 * alta la permuta: se recarga todo lo que se ve de eso, también el historial del cliente.
 * Vender o anular un consignado cambia también su consignación.
 */
function useAlGuardar() {
  const queryClient = useQueryClient()
  return () => {
    for (const clave of ['senas', 'ventas', 'vehiculos', 'presupuestos', 'notificaciones', 'consignaciones']) {
      void queryClient.invalidateQueries({ queryKey: [clave] })
    }
  }
}

function paginas<T>(clave: unknown[], ruta: string, params: Record<string, string | undefined>) {
  return {
    queryKey: clave,
    queryFn: ({ pageParam, signal }: { pageParam: number; signal: AbortSignal }) =>
      api<T[]>(ruta, { params: { ...params, limite: POR_PAGINA, desde: pageParam }, senal: signal }),
    initialPageParam: 0,
    getNextPageParam: (ultima: T[], todas: T[][]) => (ultima.length < POR_PAGINA ? undefined : todas.length * POR_PAGINA),
  }
}

// --- Señas -----------------------------------------------------------------------------

export function useSenas(estado?: EstadoSena) {
  return useInfiniteQuery(paginas<Sena>(['senas', 'lista', estado ?? ''], '/senas', { estado }))
}

/** La seña vigente del vehículo, si la puede ver quien pregunta (el vendedor, solo las suyas). */
export function useSenaVigente(vehiculoId: string, activo = true) {
  return useQuery({
    queryKey: ['senas', 'vehiculo', vehiculoId],
    queryFn: async ({ signal }) => {
      const senas = await api<Sena[]>('/senas', { params: { vehiculo_id: vehiculoId, estado: 'vigente' }, senal: signal })
      return senas[0] ?? null
    },
    enabled: activo,
  })
}

export function useCrearSena() {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (datos: SenaCrear) => api<Sena>('/senas', { metodo: 'POST', cuerpo: datos }),
    onSuccess: alGuardar,
  })
}

/** Devuelta: la agencia le devolvió la plata. Perdida: el cliente desistió y la agencia se la queda. */
export function useCerrarSena() {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: ({ id, como }: { id: string; como: 'devolver' | 'perder' }) => api<Sena>(`/senas/${id}/${como}`, { metodo: 'POST' }),
    onSuccess: alGuardar,
  })
}

// --- Ventas ----------------------------------------------------------------------------

export function useVentas(estado?: EstadoVenta) {
  return useInfiniteQuery(paginas<Venta>(['ventas', 'lista', estado ?? ''], '/ventas', { estado }))
}

export function useVenta(id: string) {
  return useQuery({
    queryKey: ['ventas', id],
    queryFn: ({ signal }) => api<Venta>(`/ventas/${id}`, { senal: signal }),
  })
}

/** La venta confirmada de un vehículo vendido (hay una sola). */
export function useVentaDelVehiculo(vehiculoId: string, activo = true) {
  return useQuery({
    queryKey: ['ventas', 'vehiculo', vehiculoId],
    queryFn: async ({ signal }) => {
      const ventas = await api<Venta[]>('/ventas', { params: { vehiculo_id: vehiculoId, estado: 'confirmada' }, senal: signal })
      return ventas[0] ?? null
    },
    enabled: activo,
  })
}

export function useCrearVenta() {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (datos: VentaCrear) => api<Venta>('/ventas', { metodo: 'POST', cuerpo: datos }),
    onSuccess: alGuardar,
  })
}

export function useAnularVenta(id: string) {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: () => api<Venta>(`/ventas/${id}/anular`, { metodo: 'POST' }),
    onSuccess: alGuardar,
  })
}

/** Para quién queda la permuta de la venta de un consignado: lo decide el dueño. */
export function useDecidirPermuta(ventaId: string) {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: ({ pagoId, destino }: { pagoId: string; destino: DestinoPermuta }) =>
      api<Venta>(`/ventas/${ventaId}/permutas/${pagoId}`, { metodo: 'POST', cuerpo: { destino } }),
    onSuccess: alGuardar,
  })
}
