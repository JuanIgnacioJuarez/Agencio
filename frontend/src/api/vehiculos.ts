/** Consultas y guardados del stock. */
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './cliente'
import type { CambioPrecio, EstadoVehiculo, Foto, TipoVehiculo, Traslado, Vehiculo, VehiculoCrear, VehiculoEditar } from './tipos'

const CLAVE = ['vehiculos'] as const
export const POR_PAGINA = 30

export type FiltrosStock = {
  buscar?: string
  /** Sin estado: todo menos lo archivado (así lo resuelve la API). */
  estado?: EstadoVehiculo
  sucursal_id?: string
  tipo_vehiculo?: TipoVehiculo
}

/** El stock de a páginas: "Cargar más" pide la siguiente. */
export function useStock(filtros: FiltrosStock) {
  return useInfiniteQuery({
    queryKey: [...CLAVE, 'lista', filtros],
    queryFn: ({ pageParam, signal }) =>
      api<Vehiculo[]>('/vehiculos', { params: { ...filtros, limite: POR_PAGINA, desde: pageParam }, senal: signal }),
    initialPageParam: 0,
    getNextPageParam: (ultima, paginas) => (ultima.length < POR_PAGINA ? undefined : paginas.length * POR_PAGINA),
  })
}

export function useVehiculo(id: string) {
  return useQuery({
    queryKey: [...CLAVE, id],
    queryFn: ({ signal }) => api<Vehiculo>(`/vehiculos/${id}`, { senal: signal }),
  })
}

export function useFotos(id: string) {
  return useQuery({
    queryKey: [...CLAVE, id, 'fotos'],
    queryFn: ({ signal }) => api<Foto[]>(`/vehiculos/${id}/fotos`, { senal: signal }),
  })
}

export function usePrecios(id: string) {
  return useQuery({
    queryKey: [...CLAVE, id, 'precios'],
    queryFn: ({ signal }) => api<CambioPrecio[]>(`/vehiculos/${id}/precios`, { senal: signal }),
  })
}

export function useTraslados(id: string) {
  return useQuery({
    queryKey: [...CLAVE, id, 'traslados'],
    queryFn: ({ signal }) => api<Traslado[]>(`/vehiculos/${id}/traslados`, { senal: signal }),
  })
}

/**
 * Cualquier cambio a un vehículo puede moverlo en la lista (estado, sucursal, precio):
 * se recarga todo lo del stock. Las notificaciones también, por el aviso al dueño.
 */
function useAlGuardar() {
  const queryClient = useQueryClient()
  return () => {
    void queryClient.invalidateQueries({ queryKey: CLAVE })
    void queryClient.invalidateQueries({ queryKey: ['notificaciones'] })
  }
}

export function useCrearVehiculo() {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (datos: VehiculoCrear) => api<Vehiculo>('/vehiculos', { metodo: 'POST', cuerpo: datos }),
    onSuccess: alGuardar,
  })
}

export function useEditarVehiculo(id: string) {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (datos: VehiculoEditar) => api<Vehiculo>(`/vehiculos/${id}`, { metodo: 'PATCH', cuerpo: datos }),
    onSuccess: alGuardar,
  })
}

export function useTrasladar(id: string) {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (sucursalDestino: string) =>
      api<Vehiculo>(`/vehiculos/${id}/traslados`, { metodo: 'POST', cuerpo: { sucursal_destino_id: sucursalDestino } }),
    onSuccess: alGuardar,
  })
}

export function useArchivar(id: string) {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: () => api<void>(`/vehiculos/${id}`, { metodo: 'DELETE' }),
    onSuccess: alGuardar,
  })
}

export function useBorrarDefinitivo(id: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => api<void>(`/vehiculos/${id}/definitivo`, { metodo: 'DELETE' }),
    onSuccess: () => {
      // El vehículo ya no existe: no se lo vuelve a pedir, se saca de la caché.
      queryClient.removeQueries({ queryKey: [...CLAVE, id] })
      void queryClient.invalidateQueries({ queryKey: [...CLAVE, 'lista'] })
    },
  })
}

/** Lo que se puede hacer con un vehículo según su estado (las mismas reglas de la API). */
export const EDITABLE: EstadoVehiculo[] = ['disponible', 'en_preparacion']
export const TRASLADABLE: EstadoVehiculo[] = [...EDITABLE, 'senado']
export const ARCHIVABLE: EstadoVehiculo[] = [...EDITABLE]

export const CARROCERIAS = {
  auto: ['sedan', 'hatchback', 'suv', 'camioneta', 'coupe', 'utilitario'],
  moto: ['calle', 'scooter', 'enduro', 'deportiva', 'custom'],
} as const
