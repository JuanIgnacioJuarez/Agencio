/** Consultas y guardados de presupuestos. */
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './cliente'
import type { EstadoPresupuesto, Presupuesto, PresupuestoCrear } from './tipos'

const CLAVE = ['presupuestos'] as const
export const POR_PAGINA = 30

export function usePresupuestos(estado?: EstadoPresupuesto) {
  return useInfiniteQuery({
    queryKey: [...CLAVE, 'lista', estado ?? ''],
    queryFn: ({ pageParam, signal }) =>
      api<Presupuesto[]>('/presupuestos', { params: { estado, limite: POR_PAGINA, desde: pageParam }, senal: signal }),
    initialPageParam: 0,
    getNextPageParam: (ultima, paginas) => (ultima.length < POR_PAGINA ? undefined : paginas.length * POR_PAGINA),
  })
}

export function usePresupuesto(id: string, activo = true) {
  return useQuery({
    enabled: activo,
    queryKey: [...CLAVE, id],
    queryFn: ({ signal }) => api<Presupuesto>(`/presupuestos/${id}`, { senal: signal }),
  })
}

/** Recarga las listas (y el historial del cliente, que también arranca con 'presupuestos'). */
function useAlGuardar() {
  const queryClient = useQueryClient()
  return (p: Presupuesto) => {
    queryClient.setQueryData([...CLAVE, p.id], p)
    void queryClient.invalidateQueries({ queryKey: CLAVE })
  }
}

export function useCrearPresupuesto() {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (datos: PresupuestoCrear) => api<Presupuesto>('/presupuestos', { metodo: 'POST', cuerpo: datos }),
    onSuccess: alGuardar,
  })
}

/** Lo que respondió el cliente: lo aceptó o no lo tomó. */
export function useResponder(id: string) {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (respuesta: 'aceptar' | 'rechazar') => api<Presupuesto>(`/presupuestos/${id}/${respuesta}`, { metodo: 'POST' }),
    onSuccess: alGuardar,
  })
}

/**
 * El PDF pide la sesión, así que no alcanza con un link: se baja con el token y se
 * entrega al navegador como un archivo.
 */
export function useDescargarPdf(p: Pick<Presupuesto, 'id' | 'numero'>) {
  return useMutation({
    mutationFn: async () => {
      const pdf = await api<Blob>(`/presupuestos/${p.id}/pdf`)
      const url = URL.createObjectURL(pdf)
      const enlace = document.createElement('a')
      enlace.href = url
      enlace.download = `presupuesto-${numeroPresupuesto(p.numero)}.pdf`
      enlace.click()
      // Se libera después: algunos navegadores leen el archivo cuando ya volvió el click.
      setTimeout(() => URL.revokeObjectURL(url), 60_000)
    },
  })
}

/** 7 → "0007", como en el PDF. */
export function numeroPresupuesto(numero: number): string {
  return String(numero).padStart(4, '0')
}
