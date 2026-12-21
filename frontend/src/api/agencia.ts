/** Consultas y guardados de la agencia: datos, logo, sucursales y equipo. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './cliente'
import type {
  Agencia,
  AgenciaEditar,
  Sucursal,
  SucursalCrear,
  SucursalEditar,
  Usuario,
  VendedorCrear,
  VendedorEditar,
} from './tipos'

export const CLAVE_AGENCIA = ['agencia'] as const
const CLAVE_SUCURSALES = ['sucursales'] as const
const CLAVE_EQUIPO = ['equipo'] as const

export function useSucursales() {
  return useQuery({
    queryKey: CLAVE_SUCURSALES,
    queryFn: ({ signal }) => api<Sucursal[]>('/sucursales', { senal: signal }),
    staleTime: 5 * 60_000,
  })
}

/** El equipo solo lo pide el dueño: para un vendedor, `activo` en false no lo pide. */
export function useEquipo(activo = true) {
  return useQuery({
    queryKey: CLAVE_EQUIPO,
    queryFn: ({ signal }) => api<Usuario[]>('/usuarios', { senal: signal }),
    enabled: activo,
  })
}

/** Después de guardar, se recargan las consultas afectadas (y la banda, si cambió el nombre). */
function useInvalidar(clave: readonly string[]) {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: clave })
}

export function useEditarAgencia() {
  const invalidar = useInvalidar(CLAVE_AGENCIA)
  return useMutation({
    mutationFn: (datos: AgenciaEditar) => api<Agencia>('/agencia', { metodo: 'PATCH', cuerpo: datos }),
    onSuccess: invalidar,
  })
}

export function useSubirLogo() {
  const invalidar = useInvalidar(CLAVE_AGENCIA)
  return useMutation({
    mutationFn: (archivo: File) => {
      const cuerpo = new FormData()
      cuerpo.append('archivo', archivo)
      return api<Agencia>('/agencia/logo', { metodo: 'PUT', cuerpo })
    },
    onSuccess: invalidar,
  })
}

export function useBorrarLogo() {
  const invalidar = useInvalidar(CLAVE_AGENCIA)
  return useMutation({
    mutationFn: () => api<Agencia>('/agencia/logo', { metodo: 'DELETE' }),
    onSuccess: invalidar,
  })
}

export function useGuardarSucursal() {
  const invalidar = useInvalidar(CLAVE_SUCURSALES)
  return useMutation({
    mutationFn: ({ id, datos }: { id?: string; datos: SucursalCrear | SucursalEditar }) =>
      id
        ? api<Sucursal>(`/sucursales/${id}`, { metodo: 'PATCH', cuerpo: datos })
        : api<Sucursal>('/sucursales', { metodo: 'POST', cuerpo: datos }),
    onSuccess: invalidar,
  })
}

export function useCrearVendedor() {
  const invalidar = useInvalidar(CLAVE_EQUIPO)
  return useMutation({
    mutationFn: (datos: VendedorCrear) => api<Usuario>('/usuarios', { metodo: 'POST', cuerpo: datos }),
    onSuccess: invalidar,
  })
}

export function useEditarVendedor() {
  const invalidar = useInvalidar(CLAVE_EQUIPO)
  return useMutation({
    mutationFn: ({ id, datos }: { id: string; datos: VendedorEditar }) =>
      api<Usuario>(`/usuarios/${id}`, { metodo: 'PATCH', cuerpo: datos }),
    onSuccess: invalidar,
  })
}
