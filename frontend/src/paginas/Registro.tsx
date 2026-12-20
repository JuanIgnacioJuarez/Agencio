import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { Link, Navigate, useNavigate } from 'react-router'
import { api } from '../api/cliente'
import type { AltaAgencia, TokenSesion } from '../api/tipos'
import { useToken } from '../sesion/sesion'
import { aSlug, PATRON_SLUG } from '../sesion/slug'
import { guardarToken } from '../sesion/token'
import { Aviso } from '../ui/Aviso'
import { Bloque } from '../ui/Bloque'
import { Boton } from '../ui/Boton'
import { Campo } from '../ui/Campo'
import { EMAIL, erroresEnCampos, vacioANulo } from '../ui/formulario'
import { Titulo } from '../ui/Titulo'
import { PantallaSimple } from './PantallaSimple'

type Datos = AltaAgencia & { repetida: string }

const CAMPOS = [
  'agencia_nombre',
  'slug',
  'agencia_email',
  'agencia_telefono',
  'sucursal_nombre',
  'sucursal_direccion',
  'sucursal_whatsapp',
  'dueno_nombre',
  'dueno_email',
  'dueno_password',
] as const

export function Registro() {
  const token = useToken()
  const navegar = useNavigate()
  const [problema, setProblema] = useState<string | null>(null)
  // El slug se arma solo con el nombre hasta que la persona lo toca.
  const [slugAMano, setSlugAMano] = useState(false)
  const {
    register,
    handleSubmit,
    setValue,
    setError,
    control,
    formState: { errors },
  } = useForm<Datos>({ defaultValues: { sucursal_nombre: 'Casa central' } })

  const registrar = useMutation({
    mutationFn: (datos: AltaAgencia) =>
      api<TokenSesion>('/auth/registro', {
        metodo: 'POST',
        cuerpo: {
          ...datos,
          agencia_telefono: vacioANulo(datos.agencia_telefono),
          sucursal_whatsapp: vacioANulo(datos.sucursal_whatsapp),
        },
      }),
    onSuccess: (sesion) => {
      guardarToken(sesion.access_token)
      navegar('/panel', { replace: true })
    },
    onError: (error) => setProblema(erroresEnCampos(error, setError, CAMPOS)),
  })

  const slug = useWatch({ control, name: 'slug' })

  if (token && !registrar.isPending && !registrar.isSuccess) return <Navigate to="/panel" replace />

  const nombre = register('agencia_nombre', {
    required: 'Poné el nombre de la agencia',
    minLength: { value: 2, message: 'Al menos 2 letras' },
  })

  return (
    <PantallaSimple>
      <Titulo detalle="Creá la cuenta de tu agencia. Después sumás a tus vendedores.">Registrar agencia</Titulo>
      <form
        onSubmit={handleSubmit((datos) => {
          setProblema(null)
          // "repetida" solo se usa acá: la API no la conoce.
          const { repetida, ...alta } = datos
          void repetida
          registrar.mutate(alta)
        })}
        className="space-y-10"
        noValidate
      >
        {problema && <Aviso>{problema}</Aviso>}

        <Bloque titulo="La agencia">
          <Campo
            etiqueta="Nombre"
            autoComplete="organization"
            {...nombre}
            onChange={(e) => {
              void nombre.onChange(e)
              if (!slugAMano) setValue('slug', aSlug(e.target.value))
            }}
            error={errors.agencia_nombre?.message}
          />
          <Campo
            etiqueta="Dirección del catálogo"
            autoCapitalize="none"
            {...register('slug', {
              required: 'Elegí la dirección',
              minLength: { value: 3, message: 'Al menos 3 caracteres' },
              pattern: { value: PATRON_SLUG, message: 'Solo minúsculas, números y guiones' },
              onChange: () => setSlugAMano(true),
            })}
            ayuda={`Tu catálogo va a quedar en ${location.host}/${slug || 'tu-agencia'}. No se puede cambiar después.`}
            error={errors.slug?.message}
          />
          <Campo
            etiqueta="Email de la agencia"
            type="email"
            inputMode="email"
            {...register('agencia_email', {
              required: 'Poné el email de la agencia',
              pattern: { value: EMAIL, message: 'Ese email no parece válido' },
            })}
            error={errors.agencia_email?.message}
          />
          <Campo etiqueta="Teléfono (opcional)" type="tel" inputMode="tel" {...register('agencia_telefono')} error={errors.agencia_telefono?.message} />
        </Bloque>

        <Bloque titulo="La primera sucursal">
          <Campo
            etiqueta="Nombre"
            {...register('sucursal_nombre', { required: 'Poné un nombre para la sucursal' })}
            error={errors.sucursal_nombre?.message}
          />
          <Campo
            etiqueta="Dirección"
            autoComplete="street-address"
            {...register('sucursal_direccion', { required: 'Poné la dirección' })}
            error={errors.sucursal_direccion?.message}
          />
          <Campo
            etiqueta="WhatsApp (opcional)"
            type="tel"
            inputMode="tel"
            ayuda="Es el que ven los clientes en el catálogo."
            {...register('sucursal_whatsapp')}
            error={errors.sucursal_whatsapp?.message}
          />
        </Bloque>

        <Bloque titulo="Tu usuario (dueño)">
          <Campo
            etiqueta="Tu nombre"
            autoComplete="name"
            {...register('dueno_nombre', { required: 'Poné tu nombre' })}
            error={errors.dueno_nombre?.message}
          />
          <Campo
            etiqueta="Tu email"
            type="email"
            inputMode="email"
            autoComplete="username"
            {...register('dueno_email', {
              required: 'Poné tu email',
              pattern: { value: EMAIL, message: 'Ese email no parece válido' },
            })}
            error={errors.dueno_email?.message}
          />
          <Campo
            etiqueta="Contraseña"
            type="password"
            autoComplete="new-password"
            ayuda="Al menos 8 caracteres."
            {...register('dueno_password', {
              required: 'Elegí una contraseña',
              minLength: { value: 8, message: 'Al menos 8 caracteres' },
            })}
            error={errors.dueno_password?.message}
          />
          <Campo
            etiqueta="Repetí la contraseña"
            type="password"
            autoComplete="new-password"
            {...register('repetida', {
              validate: (valor, datos) => valor === datos.dueno_password || 'Las contraseñas no coinciden',
            })}
            error={errors.repetida?.message}
          />
        </Bloque>

        <div className="space-y-4">
          <Boton type="submit" className="w-full" cargando={registrar.isPending}>
            Crear la cuenta
          </Boton>
          <p className="text-center text-sm text-apagado">
            ¿Ya tenés cuenta?{' '}
            <Link to="/ingresar" className="font-bold text-tinta underline underline-offset-4">
              Ingresá
            </Link>
          </p>
        </div>
      </form>
    </PantallaSimple>
  )
}
