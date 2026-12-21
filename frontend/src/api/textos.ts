/** Textos de la agencia (financiación, garantía, horarios): todos los leen, el dueño los edita. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './cliente'
import type { Texto, TextoCrear, TextoEditar } from './tipos'

export function useTextos(buscar?: string) {
  return useQuery({
    queryKey: ['textos', buscar ?? ''],
    queryFn: ({ signal }) => api<Texto[]>('/textos', { params: { buscar }, senal: signal }),
  })
}

function useAlGuardar() {
  const queryClient = useQueryClient()
  return () => void queryClient.invalidateQueries({ queryKey: ['textos'] })
}

export function useCrearTexto() {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (datos: TextoCrear) => api<Texto>('/textos', { metodo: 'POST', cuerpo: datos }),
    onSuccess: alGuardar,
  })
}

export function useEditarTexto(id: string) {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (datos: TextoEditar) => api<Texto>(`/textos/${id}`, { metodo: 'PATCH', cuerpo: datos }),
    onSuccess: alGuardar,
  })
}

export function useBorrarTexto(id: string) {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: () => api<void>(`/textos/${id}`, { metodo: 'DELETE' }),
    onSuccess: alGuardar,
  })
}
