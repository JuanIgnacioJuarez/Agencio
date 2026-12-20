import { useRef, useState } from 'react'
import { useForm } from 'react-hook-form'
import { useBorrarLogo, useEditarAgencia, useSubirLogo } from '../../api/agencia'
import type { Agencia } from '../../api/tipos'
import { useAgencia } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Bloque } from '../../ui/Bloque'
import { Boton } from '../../ui/Boton'
import { Campo } from '../../ui/Campo'
import { Cargando } from '../../ui/Cargando'
import { Confirmar } from '../../ui/Confirmar'
import { Encabezado } from '../../ui/Encabezado'
import { EMAIL, erroresEnCampos, vacioANulo } from '../../ui/formulario'
import { Titulo } from '../../ui/Titulo'

type Datos = { nombre: string; email: string; telefono: string; whatsapp: string }
const CAMPOS = ['nombre', 'email', 'telefono', 'whatsapp'] as const

export function DatosAgencia() {
  const agencia = useAgencia()
  if (agencia.isPending) return <Cargando />
  if (agencia.isError) return <Aviso>{agencia.error.message}</Aviso>
  return (
    <>
      <Titulo detalle="Salen en el catálogo, en el link del presupuesto y en el PDF.">Datos y logo</Titulo>
      <div className="space-y-12">
        <Logo agencia={agencia.data} />
        <Formulario agencia={agencia.data} />
      </div>
    </>
  )
}

function Logo({ agencia }: { agencia: Agencia }) {
  const subir = useSubirLogo()
  const borrar = useBorrarLogo()
  const avisar = useAvisar()
  const archivo = useRef<HTMLInputElement>(null)
  const error = subir.error ?? borrar.error

  return (
    <Bloque titulo="Logo">
      <div className="border-b-4 border-tinta">
        <Encabezado nombre={agencia.nombre} logoUrl={agencia.logo_url} />
      </div>
      <p className="text-sm text-apagado">
        Así se ve arriba en el panel y en el PDF. Mejor un PNG con fondo transparente; se achica solo a 600 px.
      </p>
      {error && <Aviso>{error.message}</Aviso>}
      <input
        ref={archivo}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        className="hidden"
        aria-label="Archivo del logo"
        onChange={(e) => {
          const elegido = e.target.files?.[0]
          e.target.value = '' // para poder elegir el mismo archivo otra vez
          if (elegido) subir.mutate(elegido, { onSuccess: () => avisar('Logo actualizado') })
        }}
      />
      <div className="flex flex-wrap gap-3">
        <Boton variante="secundario" cargando={subir.isPending} onClick={() => archivo.current?.click()}>
          {agencia.logo_url ? 'Cambiar logo' : 'Subir logo'}
        </Boton>
        {agencia.logo_url && (
          <Confirmar
            pregunta="Vuelve la bandera a cuadros en lugar del logo."
            cargando={borrar.isPending}
            onConfirmar={() => borrar.mutate(undefined, { onSuccess: () => avisar('Logo quitado') })}
          >
            Quitar logo
          </Confirmar>
        )}
      </div>
    </Bloque>
  )
}

function Formulario({ agencia }: { agencia: Agencia }) {
  const editar = useEditarAgencia()
  const avisar = useAvisar()
  const [problema, setProblema] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isDirty },
  } = useForm<Datos>({
    defaultValues: {
      nombre: agencia.nombre,
      email: agencia.email,
      telefono: agencia.telefono ?? '',
      whatsapp: agencia.whatsapp ?? '',
    },
  })

  return (
    <form
      noValidate
      className="space-y-6"
      onSubmit={handleSubmit((datos) => {
        setProblema(null)
        editar.mutate(
          {
            nombre: datos.nombre.trim(),
            email: datos.email.trim(),
            telefono: vacioANulo(datos.telefono),
            whatsapp: vacioANulo(datos.whatsapp),
          },
          {
            onSuccess: (guardada) => {
              reset({
                nombre: guardada.nombre,
                email: guardada.email,
                telefono: guardada.telefono ?? '',
                whatsapp: guardada.whatsapp ?? '',
              })
              avisar('Datos guardados')
            },
            onError: (error) => setProblema(erroresEnCampos(error, setError, CAMPOS)),
          },
        )
      })}
    >
      <Bloque titulo="Datos">
        {problema && <Aviso>{problema}</Aviso>}
        <Campo
          etiqueta="Nombre"
          {...register('nombre', { required: 'Poné el nombre', minLength: { value: 2, message: 'Al menos 2 letras' } })}
          error={errors.nombre?.message}
        />
        <Campo
          etiqueta="Dirección del catálogo"
          value={`${location.host}/${agencia.slug}`}
          disabled
          ayuda="No se puede cambiar: es el link que ya tienen tus clientes."
        />
        <Campo
          etiqueta="Email"
          type="email"
          inputMode="email"
          {...register('email', { required: 'Poné el email', pattern: { value: EMAIL, message: 'Ese email no parece válido' } })}
          error={errors.email?.message}
        />
        <Campo etiqueta="Teléfono" type="tel" inputMode="tel" {...register('telefono')} error={errors.telefono?.message} />
        <Campo
          etiqueta="WhatsApp"
          type="tel"
          inputMode="tel"
          ayuda="Si una sucursal no tiene WhatsApp propio, el catálogo usa este."
          {...register('whatsapp')}
          error={errors.whatsapp?.message}
        />
      </Bloque>
      <Boton type="submit" className="w-full sm:w-auto" disabled={!isDirty} cargando={editar.isPending}>
        Guardar
      </Boton>
    </form>
  )
}
