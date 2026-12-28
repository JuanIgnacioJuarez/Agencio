/** Importar el stock desde un Excel. Solo lo usa el dueño. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './cliente'
import type { AvanceImportacion, CambioDatosFila, Importacion, ImportacionResumen, ResultadoImportacion } from './tipos'

const CLAVE = ['importaciones'] as const

/** Las que quedaron a medio revisar. */
export function useImportaciones() {
  return useQuery({
    queryKey: [...CLAVE, 'abiertas'],
    queryFn: ({ signal }) => api<ImportacionResumen[]>('/importaciones', { senal: signal }),
  })
}

export function useImportacion(id: string) {
  return useQuery({
    queryKey: [...CLAVE, id],
    queryFn: ({ signal }) => api<Importacion>(`/importaciones/${id}`, { senal: signal }),
  })
}

/** La API devuelve la importación entera: va directo a la caché. */
function useAlCambiar() {
  const queryClient = useQueryClient()
  return (importacion: Importacion) => {
    queryClient.setQueryData([...CLAVE, importacion.id], importacion)
    void queryClient.invalidateQueries({ queryKey: [...CLAVE, 'abiertas'] })
  }
}

export function useSubirExcel() {
  const alCambiar = useAlCambiar()
  return useMutation({
    mutationFn: ({ archivo, sucursalId }: { archivo: File; sucursalId: string }) => {
      const cuerpo = new FormData()
      cuerpo.append('archivo', archivo)
      cuerpo.append('sucursal_id', sucursalId)
      return api<Importacion>('/importaciones', { metodo: 'POST', cuerpo })
    },
    onSuccess: alCambiar,
  })
}

/** Interpreta la tanda que sigue. Se llama hasta que no quedan pendientes. */
export function useInterpretar(id: string) {
  return useMutation({ mutationFn: () => api<AvanceImportacion>(`/importaciones/${id}/interpretar`, { metodo: 'POST' }) })
}

export function useRecargarImportacion(id: string) {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: [...CLAVE, id] })
}

export type CambioFilas = { ids: string[]; datos?: CambioDatosFila; descartar?: boolean }

export function useCambiarFilas(id: string) {
  const alCambiar = useAlCambiar()
  return useMutation({
    mutationFn: (cambio: CambioFilas) => api<Importacion>(`/importaciones/${id}/filas`, { metodo: 'PATCH', cuerpo: cambio }),
    onSuccess: alCambiar,
  })
}

export function useConfirmarImportacion(id: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (estado: 'en_preparacion' | 'disponible') =>
      api<ResultadoImportacion>(`/importaciones/${id}/confirmar`, { metodo: 'POST', cuerpo: { estado } }),
    onSuccess: () => {
      // Entraron vehículos: cambian el stock, los avisos (costos que faltan) y las métricas.
      for (const clave of [CLAVE[0], 'vehiculos', 'notificaciones', 'metricas', 'publico']) {
        void queryClient.invalidateQueries({ queryKey: [clave] })
      }
    },
  })
}

export function useBorrarImportacion() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api<void>(`/importaciones/${id}`, { metodo: 'DELETE' }),
    onSuccess: (_, id) => {
      queryClient.removeQueries({ queryKey: [...CLAVE, id] })
      void queryClient.invalidateQueries({ queryKey: [...CLAVE, 'abiertas'] })
    },
  })
}
