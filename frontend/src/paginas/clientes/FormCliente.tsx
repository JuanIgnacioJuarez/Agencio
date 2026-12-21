import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { ErrorApi } from '../../api/cliente'
import type { Cliente, Usuario } from '../../api/tipos'
import { Aviso } from '../../ui/Aviso'
import { Bloque } from '../../ui/Bloque'
import { Boton } from '../../ui/Boton'
import { AreaDeTexto, Campo, Selector } from '../../ui/Campo'
import { EMAIL, erroresEnCampos } from '../../ui/formulario'
import { CAMPOS_CLIENTE, valoresCliente, type DatosCliente } from './datosCliente'

type Props = {
  cliente?: Cliente
  /** Solo para el dueño al editar: a quién del equipo se le puede asignar. */
  equipo?: Usuario[]
  guardando: boolean
  onGuardar: (datos: DatosCliente, cambiados: Partial<Record<keyof DatosCliente, unknown>>) => Promise<unknown>
}

export function FormCliente({ cliente, equipo, guardando, onGuardar }: Props) {
  const [problema, setProblema] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, dirtyFields },
  } = useForm<DatosCliente>({ defaultValues: valoresCliente(cliente) })
  // A quién se le puede asignar: los activos, y el que lo atiende ahora aunque esté de baja.
  const asignables = equipo?.filter((u) => u.activo || u.id === cliente?.usuario_id)

  return (
    <form
      noValidate
      className="space-y-8"
      onSubmit={handleSubmit(async (datos) => {
        setProblema(null)
        try {
          await onGuardar(datos, dirtyFields)
        } catch (error) {
          // DNI repetido: 409, con el mensaje para el campo.
          if (error instanceof ErrorApi && error.status === 409) setError('dni', { type: 'api', message: error.message })
          else setProblema(erroresEnCampos(error, setError, CAMPOS_CLIENTE))
        }
      })}
    >
      {problema && <Aviso>{problema}</Aviso>}
      <Bloque titulo="Quién es">
        <div className="grid gap-5 sm:grid-cols-2">
          <Campo
            etiqueta="Nombre"
            autoComplete="off"
            maxLength={80}
            error={errors.nombre?.message}
            {...register('nombre', { validate: (v) => v.trim() !== '' || 'Poné el nombre' })}
          />
          <Campo
            etiqueta="Apellido"
            autoComplete="off"
            maxLength={80}
            error={errors.apellido?.message}
            {...register('apellido', { validate: (v) => v.trim() !== '' || 'Poné el apellido' })}
          />
        </div>
        <Campo
          etiqueta="DNI"
          inputMode="numeric"
          autoComplete="off"
          maxLength={15}
          ayuda="Opcional. Con o sin puntos."
          error={errors.dni?.message}
          {...register('dni')}
        />
      </Bloque>

      <Bloque titulo="Contacto">
        <Campo
          etiqueta="Teléfono"
          type="tel"
          inputMode="tel"
          autoComplete="off"
          maxLength={30}
          ayuda="Con código de área, para escribirle por WhatsApp. Ej.: 261 15 555-0000."
          error={errors.telefono?.message}
          {...register('telefono')}
        />
        <Campo
          etiqueta="Email"
          type="email"
          autoComplete="off"
          error={errors.email?.message}
          {...register('email', { validate: (v) => !v.trim() || EMAIL.test(v.trim()) || 'Ese email no parece válido' })}
        />
      </Bloque>

      <Bloque titulo="Notas">
        <AreaDeTexto
          etiqueta="Lo que conviene recordar"
          rows={4}
          maxLength={2000}
          placeholder="Ej.: busca una SUV hasta USD 20.000, tiene un Gol para entregar."
          error={errors.notas?.message}
          {...register('notas')}
        />
      </Bloque>

      {asignables && asignables.length > 1 && (
        <Bloque titulo="Quién lo atiende">
          <Selector
            etiqueta="Vendedor"
            ayuda="Lo que ya tiene (presupuestos, señas, ventas) queda con quien lo hizo."
            error={errors.usuario_id?.message}
            {...register('usuario_id')}
          >
            {asignables.map((u) => (
              <option key={u.id} value={u.id}>
                {u.nombre}
                {u.rol === 'dueno' ? ' (dueño)' : ''}
                {!u.activo ? ' (de baja)' : ''}
              </option>
            ))}
          </Selector>
        </Bloque>
      )}

      <Boton type="submit" className="w-full sm:w-auto" cargando={guardando}>
        {cliente ? 'Guardar cambios' : 'Guardar cliente'}
      </Boton>
    </form>
  )
}
