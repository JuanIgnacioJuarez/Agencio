/** Consultas y guardados del stock. */
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './cliente'
import type { CambioPrecio, CargaRapida, EstadoVehiculo, Foto, Origen, TipoVehiculo, Traslado, Vehiculo, VehiculoCrear, VehiculoEditar } from './tipos'

const CLAVE = ['vehiculos'] as const
export const POR_PAGINA = 30

export type FiltrosStock = {
  buscar?: string
  /** Sin estado: todo menos lo archivado (así lo resuelve la API). */
  estado?: EstadoVehiculo
  sucursal_id?: string
  tipo_vehiculo?: TipoVehiculo
  origen?: Origen
  /** Los consignados que todavía no tienen acuerdo. */
  sin_acuerdo?: boolean
}

/** El stock de a páginas: "Cargar más" pide la siguiente. */
export function useStock(filtros: FiltrosStock, activo = true) {
  return useInfiniteQuery({
    enabled: activo,
    queryKey: [...CLAVE, 'lista', filtros],
    queryFn: ({ pageParam, signal }) =>
      api<Vehiculo[]>('/vehiculos', { params: { ...filtros, limite: POR_PAGINA, desde: pageParam }, senal: signal }),
    initialPageParam: 0,
    getNextPageParam: (ultima, paginas) => (ultima.length < POR_PAGINA ? undefined : paginas.length * POR_PAGINA),
  })
}

export function useVehiculo(id: string, activo = true) {
  return useQuery({
    enabled: activo,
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

// --- Fotos ---------------------------------------------------------------------------

export const MAX_FOTOS = 20

/**
 * Las respuestas de portada y orden traen la lista entera: se pone directo en la caché.
 * La lista del stock se recarga porque puede haber cambiado la portada.
 */
function useAlCambiarFotos(id: string) {
  const queryClient = useQueryClient()
  return (fotos?: Foto[]) => {
    if (fotos) queryClient.setQueryData([...CLAVE, id, 'fotos'], fotos)
    else void queryClient.invalidateQueries({ queryKey: [...CLAVE, id, 'fotos'] })
    void queryClient.invalidateQueries({ queryKey: [...CLAVE, 'lista'] })
  }
}

/** Sube una foto. Varias se suben de a una: si falla una, las demás siguen. */
export function useSubirFoto(id: string) {
  return useMutation({
    mutationFn: (archivo: Blob) => {
      const cuerpo = new FormData()
      cuerpo.append('archivo', archivo, archivo instanceof File ? archivo.name : 'foto.jpg')
      return api<Foto>(`/vehiculos/${id}/fotos`, { metodo: 'POST', cuerpo })
    },
  })
}

export function useRecargarFotos(id: string) {
  const alCambiar = useAlCambiarFotos(id)
  return () => alCambiar()
}

export function usePortada(id: string) {
  const alCambiar = useAlCambiarFotos(id)
  return useMutation({
    mutationFn: (fotoId: string) => api<Foto[]>(`/vehiculos/${id}/fotos/${fotoId}/portada`, { metodo: 'PUT' }),
    onSuccess: alCambiar,
  })
}

export function useOrdenFotos(id: string) {
  const alCambiar = useAlCambiarFotos(id)
  return useMutation({
    mutationFn: (ids: string[]) => api<Foto[]>(`/vehiculos/${id}/fotos/orden`, { metodo: 'PUT', cuerpo: { ids } }),
    onSuccess: alCambiar,
  })
}

export function useBorrarFoto(id: string) {
  const alCambiar = useAlCambiarFotos(id)
  return useMutation({
    mutationFn: (fotoId: string) => api<void>(`/vehiculos/${id}/fotos/${fotoId}`, { metodo: 'DELETE' }),
    onSuccess: () => alCambiar(),
  })
}

// --- IA ----------------------------------------------------------------------------

/** Texto libre → borrador del vehículo. No guarda nada. */
export function useCargaRapida() {
  return useMutation({
    mutationFn: (texto: string) => api<CargaRapida>('/vehiculos/carga-rapida', { metodo: 'POST', cuerpo: { texto } }),
  })
}

/** Borrador del texto de venta. Se guarda aparte, después de revisarlo. */
export function useGenerarDescripcion(id: string) {
  return useMutation({
    mutationFn: () => api<{ descripcion: string }>(`/vehiculos/${id}/descripcion`, { metodo: 'POST' }),
  })
}

/** Lo que se puede hacer con un vehículo según su estado (las mismas reglas de la API). */
export const EDITABLE: EstadoVehiculo[] = ['disponible', 'en_preparacion']
export const TRASLADABLE: EstadoVehiculo[] = [...EDITABLE, 'senado']
export const ARCHIVABLE: EstadoVehiculo[] = [...EDITABLE]
/** Se presupuesta y se vende también señado: la API revisa que sea el cliente que señó. */
export const PRESUPUESTABLE: EstadoVehiculo[] = [...EDITABLE, 'senado']
export const SENABLE: EstadoVehiculo[] = [...EDITABLE]

export const COMBUSTIBLES = ['nafta', 'diesel', 'gnc', 'hibrido', 'electrico'] as const
export const COLORES = ['blanco', 'negro', 'gris', 'plata', 'rojo', 'azul', 'verde', 'beige', 'marron', 'amarillo', 'naranja', 'bordo', 'otro'] as const
/** Sugerencias para el campo marca: se puede escribir cualquier otra. */
export const MARCAS = [
  'Chevrolet', 'Citroën', 'Fiat', 'Ford', 'Honda', 'Hyundai', 'Jeep', 'Nissan', 'Peugeot', 'Ram', 'Renault', 'Toyota', 'Volkswagen',
  'Bajaj', 'Benelli', 'Corven', 'Gilera', 'Kawasaki', 'Motomel', 'Yamaha', 'Zanella',
]
export const MONEDAS = [
  { valor: 'ARS', texto: 'Pesos' },
  { valor: 'USD', texto: 'Dólares' },
]
export const ANIO_MAXIMO = new Date().getFullYear() + 1

export const CARROCERIAS = {
  auto: ['sedan', 'hatchback', 'suv', 'camioneta', 'coupe', 'utilitario'],
  moto: ['calle', 'scooter', 'enduro', 'deportiva', 'custom'],
} as const
