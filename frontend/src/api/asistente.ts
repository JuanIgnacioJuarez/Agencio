/** La charla con el asistente. Vive en memoria: se borra al salir o al recargar la página. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './cliente'
import type { AccionAsistente, RespuestaAsistente } from './tipos'

export type MensajeCharla =
  | { rol: 'usuario'; texto: string }
  | { rol: 'asistente'; texto: string; acciones: AccionAsistente[] }
  | { rol: 'error'; texto: string }

export type Charla = { conversacionId: string | null; mensajes: MensajeCharla[] }

const CLAVE = ['asistente', 'charla']
const VACIA: Charla = { conversacionId: null, mensajes: [] }

/**
 * En la caché de consultas y no en el estado de la pantalla: así sobrevive a ir a ver el
 * presupuesto que armó y volver. Al cerrar sesión, la caché se vacía con todo lo demás.
 */
export function useCharla() {
  const queryClient = useQueryClient()
  return useQuery({
    queryKey: CLAVE,
    queryFn: () => queryClient.getQueryData<Charla>(CLAVE) ?? VACIA,
    initialData: VACIA,
    staleTime: Infinity,
    gcTime: Infinity,
  })
}

export function useEnviar() {
  const queryClient = useQueryClient()
  const agregar = (m: MensajeCharla, conversacionId?: string) =>
    queryClient.setQueryData<Charla>(CLAVE, (c = VACIA) => ({
      conversacionId: conversacionId ?? c.conversacionId,
      mensajes: [...c.mensajes, m],
    }))

  return useMutation({
    mutationFn: (mensaje: string) => {
      const { conversacionId } = queryClient.getQueryData<Charla>(CLAVE) ?? VACIA
      return api<RespuestaAsistente>('/asistente', { metodo: 'POST', cuerpo: { mensaje, conversacion_id: conversacionId } })
    },
    onMutate: (mensaje) => agregar({ rol: 'usuario', texto: mensaje }),
    onSuccess: (r) => {
      agregar({ rol: 'asistente', texto: r.respuesta, acciones: r.acciones }, r.conversacion_id)
      // Lo que creó tiene que aparecer en las listas.
      if (r.acciones.some((a) => a.ok)) {
        for (const clave of ['presupuestos', 'clientes']) void queryClient.invalidateQueries({ queryKey: [clave] })
      }
    },
    onError: (error) => agregar({ rol: 'error', texto: error.message }),
  })
}

export function useCharlaNueva() {
  const queryClient = useQueryClient()
  return () => queryClient.setQueryData<Charla>(CLAVE, VACIA)
}
