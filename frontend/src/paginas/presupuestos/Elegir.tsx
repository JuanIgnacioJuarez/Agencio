import { useState, type ReactNode } from 'react'
import { useForm } from 'react-hook-form'
import { useCliente, useClientes, useCrearCliente } from '../../api/clientes'
import type { EstadoVehiculo } from '../../api/tipos'
import { PRESUPUESTABLE, useStock, useVehiculo, type FiltrosStock } from '../../api/vehiculos'
import { Aviso } from '../../ui/Aviso'
import { Boton } from '../../ui/Boton'
import { Buscador } from '../../ui/Buscador'
import { Campo } from '../../ui/Campo'
import { Estado } from '../../ui/Estado'
import { erroresEnCampos, vacioANulo } from '../../ui/formulario'
import { km, plata } from '../../ui/formato'
import { nombreCompleto } from '../clientes/datosCliente'

const MOSTRAR = 8

/** Lo elegido, con un botón para cambiarlo. */
function Elegido({ children, onCambiar }: { children: ReactNode; onCambiar: () => void }) {
  return (
    <div className="flex items-start justify-between gap-3 border-l-4 border-tinta bg-white p-3">
      <div className="min-w-0">{children}</div>
      <Boton variante="texto" className="min-h-0 px-0" onClick={onCambiar}>
        Cambiar
      </Boton>
    </div>
  )
}

function Opcion({ children, onClick }: { children: ReactNode; onClick: () => void }) {
  return (
    <li>
      <button type="button" onClick={onClick} className="block w-full bg-white p-3 text-left hover:bg-fondo">
        {children}
      </button>
    </li>
  )
}

export function ElegirVehiculo({
  id,
  onElegir,
  estados = PRESUPUESTABLE,
  filtros = {},
}: {
  id: string | null
  onElegir: (id: string | null) => void
  /** Los que se ofrecen: para señar no va uno ya señado. */
  estados?: EstadoVehiculo[]
  /** Lo que filtra la API: para consignar, los consignados sin acuerdo. */
  filtros?: FiltrosStock
}) {
  const elegido = useVehiculo(id ?? '', id !== null)
  const [buscar, setBuscar] = useState('')
  const stock = useStock({ ...filtros, buscar: buscar || undefined }, id === null)

  if (id) {
    if (elegido.isError) return <Aviso>{elegido.error.message}</Aviso>
    const v = elegido.data
    return (
      <Elegido onCambiar={() => onElegir(null)}>
        {v ? (
          <>
            <p className="titulo text-sm">
              {v.marca} {v.modelo} {v.anio}
            </p>
            <p className="text-sm text-apagado">{[v.version, km(v.kilometraje), v.patente].filter(Boolean).join(' · ')}</p>
            <p className="mt-1 flex items-center gap-3">
              <span className="font-bold">{plata(v.precio, v.moneda_precio)}</span> <Estado estado={v.estado} />
            </p>
          </>
        ) : (
          <p className="text-sm text-apagado">Cargando…</p>
        )}
      </Elegido>
    )
  }
  const opciones = (stock.data?.pages[0] ?? []).filter((v) => estados.includes(v.estado)).slice(0, MOSTRAR)
  return (
    <div className="space-y-2">
      <Buscador etiqueta="Buscar el vehículo" placeholder="Marca, modelo, patente o año" onBuscar={setBuscar} />
      {stock.isError && <Aviso>{stock.error.message}</Aviso>}
      {stock.isSuccess && opciones.length === 0 && <p className="text-sm text-apagado">No hay vehículos para elegir con esa búsqueda.</p>}
      <ul className="divide-y divide-linea">
        {opciones.map((v) => (
          <Opcion key={v.id} onClick={() => onElegir(v.id)}>
            <span className="titulo block text-sm">
              {v.marca} {v.modelo} {v.anio}
            </span>
            <span className="text-sm text-apagado">
              {plata(v.precio, v.moneda_precio)}
              {v.patente && ` · ${v.patente}`}
              {v.estado === 'senado' && ' · Señado'}
            </span>
          </Opcion>
        ))}
      </ul>
    </div>
  )
}

export function ElegirCliente({ id, onElegir }: { id: string | null; onElegir: (id: string | null) => void }) {
  const elegido = useCliente(id ?? '', id !== null)
  const [buscar, setBuscar] = useState('')
  const [nuevo, setNuevo] = useState(false)
  const clientes = useClientes(buscar || undefined, id === null && !nuevo)

  if (id) {
    if (elegido.isError) return <Aviso>{elegido.error.message}</Aviso>
    const c = elegido.data
    return (
      <Elegido onCambiar={() => onElegir(null)}>
        {c ? (
          <>
            <p className="titulo text-sm">{nombreCompleto(c)}</p>
            <p className="text-sm text-apagado">{c.telefono ?? 'Sin teléfono'}</p>
          </>
        ) : (
          <p className="text-sm text-apagado">Cargando…</p>
        )}
      </Elegido>
    )
  }
  if (nuevo) return <ClienteNuevo onCreado={onElegir} onCancelar={() => setNuevo(false)} />

  const opciones = (clientes.data?.pages[0] ?? []).slice(0, MOSTRAR)
  return (
    <div className="space-y-2">
      <Buscador etiqueta="Buscar el cliente" placeholder="Nombre, DNI o teléfono" onBuscar={setBuscar} />
      {clientes.isError && <Aviso>{clientes.error.message}</Aviso>}
      {clientes.isSuccess && opciones.length === 0 && <p className="text-sm text-apagado">No hay clientes con esa búsqueda.</p>}
      <ul className="divide-y divide-linea">
        {opciones.map((c) => (
          <Opcion key={c.id} onClick={() => onElegir(c.id)}>
            <span className="titulo block text-sm">{nombreCompleto(c)}</span>
            <span className="text-sm text-apagado">{c.telefono ?? 'Sin teléfono'}</span>
          </Opcion>
        ))}
      </ul>
      <Boton variante="secundario" className="w-full sm:w-auto" onClick={() => setNuevo(true)}>
        + Cliente nuevo
      </Boton>
    </div>
  )
}

type DatosNuevo = { nombre: string; apellido: string; telefono: string }

/** Lo mínimo para presupuestarle a alguien que llegó recién; lo demás, desde su ficha. */
function ClienteNuevo({ onCreado, onCancelar }: { onCreado: (id: string) => void; onCancelar: () => void }) {
  const crear = useCrearCliente()
  const [problema, setProblema] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<DatosNuevo>({ defaultValues: { nombre: '', apellido: '', telefono: '' } })
  // No es un <form>: está adentro del formulario del presupuesto, y no se anidan.
  const guardar = handleSubmit((d) =>
    crear.mutate(
      { nombre: d.nombre.trim(), apellido: d.apellido.trim(), telefono: vacioANulo(d.telefono) },
      {
        onSuccess: (c) => onCreado(c.id),
        onError: (error) => setProblema(erroresEnCampos(error, setError, ['nombre', 'apellido', 'telefono'])),
      },
    ),
  )
  return (
    <div className="space-y-5 border-l-4 border-tinta bg-white p-4">
      {problema && <Aviso>{problema}</Aviso>}
      <div className="grid gap-5 sm:grid-cols-2">
        <Campo etiqueta="Nombre" autoComplete="off" error={errors.nombre?.message} {...register('nombre', { validate: (v) => v.trim() !== '' || 'Poné el nombre' })} />
        <Campo etiqueta="Apellido" autoComplete="off" error={errors.apellido?.message} {...register('apellido', { validate: (v) => v.trim() !== '' || 'Poné el apellido' })} />
      </div>
      <Campo etiqueta="Teléfono" type="tel" inputMode="tel" autoComplete="off" ayuda="Con código de área, para mandarle el presupuesto por WhatsApp." {...register('telefono')} />
      <div className="flex gap-3">
        <Boton cargando={crear.isPending} onClick={() => void guardar()}>
          Guardar cliente
        </Boton>
        <Boton variante="texto" onClick={onCancelar}>
          Cancelar
        </Boton>
      </div>
    </div>
  )
}
