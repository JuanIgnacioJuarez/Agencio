import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router'
import { api, ErrorApi } from '../api/cliente'
import type { TokenSesion } from '../api/tipos'
import { destinoSeguro } from '../sesion/destino'
import { useToken } from '../sesion/sesion'
import { guardarToken } from '../sesion/token'
import { Aviso } from '../ui/Aviso'
import { Boton } from '../ui/Boton'
import { Campo } from '../ui/Campo'
import { Titulo } from '../ui/Titulo'
import { PantallaSimple } from './PantallaSimple'

export function Ingresar() {
  const token = useToken()
  const navegar = useNavigate()
  const [params] = useSearchParams()
  const destino = destinoSeguro(params.get('volver'))
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  const ingresar = useMutation({
    mutationFn: () => api<TokenSesion>('/auth/login', { metodo: 'POST', cuerpo: { email, password } }),
    onSuccess: (sesion) => {
      guardarToken(sesion.access_token)
      navegar(sesion.debe_cambiar_password ? '/cambiar-password' : destino, { replace: true })
    },
  })

  if (token && !ingresar.isPending && !ingresar.isSuccess) return <Navigate to={destino} replace />

  function enviar(evento: FormEvent) {
    evento.preventDefault()
    ingresar.mutate()
  }

  const error = ingresar.error instanceof ErrorApi ? ingresar.error : null
  return (
    <PantallaSimple>
      <Titulo detalle="Entrá con el email y la contraseña de tu usuario.">Ingresar</Titulo>
      <form onSubmit={enviar} className="space-y-6" noValidate>
        {ingresar.isError && <Aviso>{ingresar.error.message}</Aviso>}
        <Campo
          etiqueta="Email"
          type="email"
          autoComplete="username"
          inputMode="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={error?.campos.email}
        />
        <Campo
          etiqueta="Contraseña"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <Boton type="submit" className="w-full" cargando={ingresar.isPending}>
          Ingresar
        </Boton>
        <p className="text-center text-sm text-apagado">
          ¿Tu agencia todavía no usa Agencio?{' '}
          <Link to="/registro" className="font-bold text-tinta underline underline-offset-4">
            Registrala
          </Link>
        </p>
      </form>
    </PantallaSimple>
  )
}
