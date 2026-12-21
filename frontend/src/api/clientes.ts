/** Consultas y guardados de clientes, y lo que cada uno tiene en la agencia. */
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './cliente'
import type { Cliente, ClienteCrear, ClienteEditar, Presupuesto, Sena, Venta } from './tipos'

const CLAVE = ['clientes'] as const
export const POR_PAGINA = 50

export function useClientes(buscar?: string, activo = true) {
  return useInfiniteQuery({
    enabled: activo,
    queryKey: [...CLAVE, 'lista', buscar ?? ''],
    queryFn: ({ pageParam, signal }) =>
      api<Cliente[]>('/clientes', { params: { buscar, limite: POR_PAGINA, desde: pageParam }, senal: signal }),
    initialPageParam: 0,
    getNextPageParam: (ultima, paginas) => (ultima.length < POR_PAGINA ? undefined : paginas.length * POR_PAGINA),
  })
}

export function useCliente(id: string, activo = true) {
  return useQuery({
    enabled: activo,
    queryKey: [...CLAVE, id],
    queryFn: ({ signal }) => api<Cliente>(`/clientes/${id}`, { senal: signal }),
  })
}

function useAlGuardar() {
  const queryClient = useQueryClient()
  return () => void queryClient.invalidateQueries({ queryKey: CLAVE })
}

export function useCrearCliente() {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (datos: ClienteCrear) => api<Cliente>('/clientes', { metodo: 'POST', cuerpo: datos }),
    onSuccess: alGuardar,
  })
}

export function useEditarCliente(id: string) {
  const alGuardar = useAlGuardar()
  return useMutation({
    mutationFn: (datos: ClienteEditar) => api<Cliente>(`/clientes/${id}`, { metodo: 'PATCH', cuerpo: datos }),
    onSuccess: alGuardar,
  })
}

/*
 * Lo que tiene el cliente. Las claves arrancan con 'presupuestos', 'senas' y 'ventas':
 * al cargar uno nuevo en esas pantallas, se invalida también lo que se ve acá.
 */
const HISTORIAL = 100

export function usePresupuestosDe(clienteId: string) {
  return useQuery({
    queryKey: ['presupuestos', 'cliente', clienteId],
    queryFn: ({ signal }) =>
      api<Presupuesto[]>('/presupuestos', { params: { cliente_id: clienteId, limite: HISTORIAL }, senal: signal }),
  })
}

export function useSenasDe(clienteId: string) {
  return useQuery({
    queryKey: ['senas', 'cliente', clienteId],
    queryFn: ({ signal }) => api<Sena[]>('/senas', { params: { cliente_id: clienteId, limite: HISTORIAL }, senal: signal }),
  })
}

export function useVentasDe(clienteId: string) {
  return useQuery({
    queryKey: ['ventas', 'cliente', clienteId],
    queryFn: ({ signal }) => api<Venta[]>('/ventas', { params: { cliente_id: clienteId, limite: HISTORIAL }, senal: signal }),
  })
}
