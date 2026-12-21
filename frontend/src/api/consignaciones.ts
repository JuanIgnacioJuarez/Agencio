/** Consultas y guardados de consignaciones. Todo esto es solo del dueño. */
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './cliente'
import type { CambioConsignacion, Consignacion, ConsignacionCambiar, ConsignacionCrear, EstadoConsignacion } from './tipos'

export const POR_PAGINA = 30
/** El tope de la API por página: alcanza para sumar la deuda con todos los consignantes. */
const TOPE = 100

/** Una consignación cambia el vehículo (retirado), los presupuestos y el aviso de acuerdo pendiente. */
function useAlGuardar() {
  const queryClient = useQueryClient()
  return () => {
    for (const clave of ['consignaciones', 'vehiculos', 'presupuestos', 'notificaciones']) {
      void queryClient.invalidateQueries({ queryKey: [clave] })
    }
  }
}

export type FiltroConsignaciones = { estado?: EstadoConsignacion; liquidado?: boolean }

export function useConsignaciones(filtro: FiltroConsignaciones) {
  return useInfiniteQuery({
    queryKey: ['consignaciones', 'lista', filtro],
    queryFn: ({ pageParam, signal }) =>
      api<Consignacion[]>('/consignaciones', { params: { ...filtro, limite: POR_PAGINA, desde: pageParam }, senal: signal }),
    initialPageParam: 0,
    getNextPageParam: (ultima, todas) => (ultima.length < POR_PAGINA ? undefined : todas.length * POR_PAGINA),
  })
}

/** Las vendidas sin liquidar: lo que la agencia le debe a cada consignante. */
export function usePorLiquidar() {
  return useQuery({
    queryKey: ['consignaciones', 'por-liquidar'],
    queryFn: ({ signal }) =>
      api<Consignacion[]>('/consignaciones', { params: { estado: 'vendida', liquidado: false, limite: TOPE }, senal: signal }),
  })
}

export function useConsignacion(id: string) {
  return useQuery({
    queryKey: ['consignaciones', id],
    queryFn: ({ signal }) => api<Consignacion>(`/consignaciones/${id}`, { senal: signal }),
  })
}

/** La consignación del vehículo, si tiene (hay una sola). */
export function useConsignacionDelVehiculo(vehiculoId: string, activo = true) {
  return useQuery({
    queryKey: ['consignaciones', 'vehiculo', vehiculoId],
    queryFn: async ({ signal }) => {
      const lista = await api<Consignacion[]>('/consignaciones', { params: { vehiculo_id: vehiculoId }, senal: signal })
      return lista[0] ?? null
    },
    enabled: activo,
  })
}

export function useCambiosConsignacion(id: string) {
  return useQuery({
    queryKey: ['consignaciones', id, 'cambios'],
    queryFn: ({ signal }) => api<CambioConsignacion[]>(`/consignaciones/${id}/cambios`, { senal: signal }),
  })
}

export function useCrearConsignacion() {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (datos: ConsignacionCrear) => api<Consignacion>('/consignaciones', { metodo: 'POST', cuerpo: datos }),
    onSuccess: alGuardar,
  })
}

export function useCambiarAcuerdo(id: string) {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (datos: ConsignacionCambiar) => api<Consignacion>(`/consignaciones/${id}`, { metodo: 'PATCH', cuerpo: datos }),
    onSuccess: alGuardar,
  })
}

export function useLiquidar(id: string) {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (cotizacion_usd: string | null) =>
      api<Consignacion>(`/consignaciones/${id}/liquidar`, { metodo: 'POST', cuerpo: { cotizacion_usd } }),
    onSuccess: alGuardar,
  })
}

export function useRetirar(id: string) {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: () => api<Consignacion>(`/consignaciones/${id}/retirar`, { metodo: 'POST' }),
    onSuccess: alGuardar,
  })
}
