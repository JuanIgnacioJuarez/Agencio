/** El catálogo que ve un comprador, sin sesión. La API solo da vehículos disponibles y datos públicos. */
import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { api } from './cliente'
import type { AgenciaPublica, Catalogo, PresupuestoPublico, VehiculoPublico } from './tipos'

export const POR_PAGINA = 24
/** De los más nuevos, cuántos se miran para encontrar los que tienen foto. */
const CANDIDATOS = 12
export const MAX_DESTACADOS = 5

/** Los filtros tal como van en la URL: los valida la API. */
export type FiltrosCatalogo = Partial<Record<(typeof CLAVES_FILTRO)[number], string>>
export const CLAVES_FILTRO = [
  'tipo_vehiculo', 'marca', 'moneda', 'precio_min', 'precio_max', 'anio_min', 'anio_max', 'combustible', 'transmision', 'carroceria',
] as const

const base = (slug: string) => `/publico/agencias/${encodeURIComponent(slug)}`

export function useAgenciaPublica(slug: string) {
  return useQuery({
    queryKey: ['publico', slug, 'agencia'],
    queryFn: ({ signal }) => api<AgenciaPublica>(base(slug), { senal: signal }),
  })
}

export function useCatalogo(slug: string, filtros: FiltrosCatalogo, orden: string, activo = true) {
  return useInfiniteQuery({
    enabled: activo,
    queryKey: ['publico', slug, 'catalogo', filtros, orden],
    queryFn: ({ pageParam, signal }) =>
      api<Catalogo>(`${base(slug)}/vehiculos`, { params: { ...filtros, orden, limite: POR_PAGINA, desde: pageParam }, senal: signal }),
    initialPageParam: 0,
    getNextPageParam: (_ultima, paginas) => {
      const vistos = paginas.reduce((n, p) => n + p.vehiculos.length, 0)
      return vistos < paginas[0].total ? vistos : undefined
    },
    // Al filtrar, la grilla anterior queda hasta que llega la nueva: la página no salta.
    placeholderData: keepPreviousData,
  })
}

/** Los más nuevos con foto, para el collage de arriba. */
export function useDestacados(slug: string, activo: boolean) {
  return useQuery({
    enabled: activo,
    queryKey: ['publico', slug, 'destacados'],
    queryFn: async ({ signal }) => {
      const { vehiculos } = await api<Catalogo>(`${base(slug)}/vehiculos`, { params: { limite: CANDIDATOS }, senal: signal })
      return vehiculos.filter((v) => v.portada_url).slice(0, MAX_DESTACADOS)
    },
  })
}

export function useVehiculoPublico(slug: string, id: string, activo = true) {
  return useQuery({
    enabled: activo,
    queryKey: ['publico', slug, 'vehiculo', id],
    queryFn: ({ signal }) => api<VehiculoPublico>(`${base(slug)}/vehiculos/${encodeURIComponent(id)}`, { senal: signal }),
  })
}

/** El presupuesto que se comparte por link: el token es la única llave. */
export function usePresupuestoPublico(token: string) {
  return useQuery({
    queryKey: ['publico', 'presupuesto', token],
    queryFn: ({ signal }) => api<PresupuestoPublico>(`/publico/presupuestos/${encodeURIComponent(token)}`, { senal: signal }),
  })
}
