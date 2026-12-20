import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useGuardarSucursal, useSucursales } from '../../api/agencia'
import type { Sucursal } from '../../api/tipos'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Boton } from '../../ui/Boton'
import { Campo } from '../../ui/Campo'
import { Cargando } from '../../ui/Cargando'
import { erroresEnCampos, vacioANulo } from '../../ui/formulario'
import { Titulo } from '../../ui/Titulo'

type Datos = { nombre: string; direccion: string; telefono: string; whatsapp: string }
const CAMPOS = ['nombre', 'direccion', 'telefono', 'whatsapp'] as const

export function Sucursales() {
  const sucursales = useSucursales()
  // null: nada abierto; 'nueva': el alta; un id: esa sucursal en edición.
  const [abierta, setAbierta] = useState<string | null>(null)

  return (
    <>
      <Titulo detalle="Cada vehículo y cada vendedor es de una sucursal.">Sucursales</Titulo>
      {sucursales.isPending && <Cargando />}
      {sucursales.isError && <Aviso>{sucursales.error.message}</Aviso>}
      {sucursales.data && (
        <ul className="space-y-3">
          {sucursales.data.map((s) => (
            <li key={s.id} className="border-t-4 border-tinta bg-white p-4">
              {abierta === s.id ? (
                <FormSucursal sucursal={s} onListo={() => setAbierta(null)} />
              ) : (
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0">
                    <p className="titulo text-sm">{s.nombre}</p>
                    <p className="text-sm">{s.direccion}</p>
                    <p className="text-sm text-apagado">
                      {[s.telefono && `Tel. ${s.telefono}`, s.whatsapp && `WhatsApp ${s.whatsapp}`].filter(Boolean).join(' · ') ||
                        'Sin teléfono'}
                    </p>
                  </div>
                  <Boton variante="texto" className="min-h-0 px-0" onClick={() => setAbierta(s.id)} aria-label={`Editar ${s.nombre}`}>
                    Editar
                  </Boton>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      <div className="mt-6">
        {abierta === 'nueva' ? (
          <div className="border-t-4 border-tinta bg-white p-4">
            <FormSucursal onListo={() => setAbierta(null)} />
          </div>
        ) : (
          <Boton variante="secundario" className="w-full sm:w-auto" onClick={() => setAbierta('nueva')}>
            Nueva sucursal
          </Boton>
        )}
      </div>
    </>
  )
}

function FormSucursal({ sucursal, onListo }: { sucursal?: Sucursal; onListo: () => void }) {
  const guardar = useGuardarSucursal()
  const avisar = useAvisar()
  const [problema, setProblema] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Datos>({
    defaultValues: {
      nombre: sucursal?.nombre ?? '',
      direccion: sucursal?.direccion ?? '',
      telefono: sucursal?.telefono ?? '',
      whatsapp: sucursal?.whatsapp ?? '',
    },
  })

  return (
    <form
      noValidate
      className="space-y-5"
      onSubmit={handleSubmit((datos) => {
        setProblema(null)
        guardar.mutate(
          {
            id: sucursal?.id,
            datos: {
              nombre: datos.nombre.trim(),
              direccion: datos.direccion.trim(),
              telefono: vacioANulo(datos.telefono),
              whatsapp: vacioANulo(datos.whatsapp),
            },
          },
          {
            onSuccess: () => {
              avisar(sucursal ? 'Sucursal guardada' : 'Sucursal creada')
              onListo()
            },
            onError: (error) => setProblema(erroresEnCampos(error, setError, CAMPOS)),
          },
        )
      })}
    >
      <p className="titulo text-xs">{sucursal ? `Editar ${sucursal.nombre}` : 'Nueva sucursal'}</p>
      {problema && <Aviso>{problema}</Aviso>}
      <Campo
        etiqueta="Nombre"
        {...register('nombre', { required: 'Poné un nombre', minLength: { value: 2, message: 'Al menos 2 letras' } })}
        error={errors.nombre?.message}
      />
      <Campo
        etiqueta="Dirección"
        {...register('direccion', { required: 'Poné la dirección', minLength: { value: 2, message: 'Al menos 2 letras' } })}
        error={errors.direccion?.message}
      />
      <Campo etiqueta="Teléfono" type="tel" inputMode="tel" {...register('telefono')} error={errors.telefono?.message} />
      <Campo etiqueta="WhatsApp" type="tel" inputMode="tel" {...register('whatsapp')} error={errors.whatsapp?.message} />
      <div className="flex gap-3">
        <Boton type="submit" cargando={guardar.isPending}>
          Guardar
        </Boton>
        <Boton variante="texto" onClick={onListo}>
          Cancelar
        </Boton>
      </div>
    </form>
  )
}
