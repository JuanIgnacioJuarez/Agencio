import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { api, ErrorApi } from '../api/cliente'
import { CLAVE_YO, useCerrarSesion, useToken, useUsuario } from '../sesion/sesion'
import { Aviso } from '../ui/Aviso'
import { Boton } from '../ui/Boton'
import { Campo } from '../ui/Campo'
import { Titulo } from '../ui/Titulo'
import { PantallaSimple } from './PantallaSimple'

const MINIMO = 8

export function CambiarPassword() {
  const token = useToken()
  const usuario = useUsuario()
  const navegar = useNavigate()
  const queryClient = useQueryClient()
  const salir = useCerrarSesion()
  const [actual, setActual] = useState('')
  const [nueva, setNueva] = useState('')
  const [repetida, setRepetida] = useState('')
  const [problema, setProblema] = useState<string | null>(null)

  const cambiar = useMutation({
    mutationFn: () =>
      api<void>('/auth/cambiar-password', {
        metodo: 'POST',
        cuerpo: { password_actual: actual, password_nueva: nueva },
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: CLAVE_YO })
      navegar('/panel', { replace: true })
    },
  })

  if (!token) return <Navigate to="/ingresar" replace />

  function enviar(evento: FormEvent) {
    evento.preventDefault()
    // Lo mismo que valida la API, pero sin esperar la respuesta.
    if (nueva.length < MINIMO) return setProblema(`La contraseña nueva tiene que tener al menos ${MINIMO} caracteres`)
    if (nueva !== repetida) return setProblema('Las dos contraseñas nuevas no coinciden')
    setProblema(null)
    cambiar.mutate()
  }

  const inicial = usuario.data?.debe_cambiar_password
  const error = cambiar.error instanceof ErrorApi ? cambiar.error : null
  return (
    <PantallaSimple>
      <Titulo
        detalle={
          inicial
            ? 'Es tu primer ingreso: elegí una contraseña propia para seguir.'
            : 'Elegí una contraseña nueva.'
        }
      >
        Cambiar contraseña
      </Titulo>
      <form onSubmit={enviar} className="space-y-6" noValidate>
        {(problema || cambiar.isError) && <Aviso>{problema ?? cambiar.error?.message}</Aviso>}
        <Campo
          etiqueta="Contraseña actual"
          type="password"
          autoComplete="current-password"
          required
          value={actual}
          onChange={(e) => setActual(e.target.value)}
        />
        <Campo
          etiqueta="Contraseña nueva"
          type="password"
          autoComplete="new-password"
          required
          minLength={MINIMO}
          ayuda={`Al menos ${MINIMO} caracteres.`}
          value={nueva}
          onChange={(e) => setNueva(e.target.value)}
          error={error?.campos.password_nueva}
        />
        <Campo
          etiqueta="Repetí la contraseña nueva"
          type="password"
          autoComplete="new-password"
          required
          value={repetida}
          onChange={(e) => setRepetida(e.target.value)}
        />
        <Boton type="submit" className="w-full" cargando={cambiar.isPending}>
          Guardar
        </Boton>
        <Boton variante="texto" className="w-full" onClick={salir}>
          Salir
        </Boton>
      </form>
    </PantallaSimple>
  )
}
