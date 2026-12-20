import { useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { useSucursales } from '../../api/agencia'
import type { Sucursal, Vehiculo } from '../../api/tipos'
import {
  ARCHIVABLE,
  EDITABLE,
  TRASLADABLE,
  useArchivar,
  useBorrarDefinitivo,
  useFotos,
  usePrecios,
  useTrasladar,
  useTraslados,
  useVehiculo,
} from '../../api/vehiculos'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Bandera } from '../../ui/Bandera'
import { Boton } from '../../ui/Boton'
import { Selector } from '../../ui/Campo'
import { Cargando } from '../../ui/Cargando'
import { Confirmar } from '../../ui/Confirmar'
import { Estado } from '../../ui/Estado'
import { etiqueta, fecha, km, plata } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'

export function Ficha() {
  const { id = '' } = useParams()
  const vehiculo = useVehiculo(id)
  const sucursales = useSucursales()
  const esDueno = useUsuario().data?.rol === 'dueno'

  if (vehiculo.isPending) return <Cargando />
  if (vehiculo.isError) return <Aviso>{vehiculo.error.message}</Aviso>
  const v = vehiculo.data
  const nombreSucursal = new Map(sucursales.data?.map((s) => [s.id, s.nombre]))

  return (
    <>
      <Link to="/panel/stock" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Stock
      </Link>
      <Fotos id={v.id} />
      <Titulo detalle={v.version}>
        {v.marca} {v.modelo}
      </Titulo>

      <div className="mb-8 flex flex-wrap items-center gap-3">
        <p className="text-3xl font-bold">{plata(v.precio, v.moneda_precio)}</p>
        <Estado estado={v.estado} />
      </div>

      {esDueno && v.origen !== 'consignacion' && <Costo vehiculo={v} />}

      <dl className="mb-8 grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3">
        <Dato nombre="Año">{v.anio}</Dato>
        <Dato nombre="Kilometraje">{km(v.kilometraje)}</Dato>
        <Dato nombre="Combustible">{etiqueta(v.combustible)}</Dato>
        <Dato nombre="Transmisión">{etiqueta(v.transmision)}</Dato>
        <Dato nombre="Carrocería">{etiqueta(v.carroceria)}</Dato>
        {v.cilindrada && <Dato nombre="Cilindrada">{v.cilindrada} cc</Dato>}
        <Dato nombre="Color">{[etiqueta(v.color), v.color_detalle].filter(Boolean).join(' · ')}</Dato>
        <Dato nombre="Patente">{v.patente ?? '—'}</Dato>
        <Dato nombre="Origen">{etiqueta(v.origen)}</Dato>
        <Dato nombre="Sucursal">{nombreSucursal.get(v.sucursal_id) ?? '—'}</Dato>
        <Dato nombre="Toma permuta">{v.recibe_permuta ? 'Sí' : 'No'}</Dato>
        <Dato nombre="Cargado">{fecha(v.creado_en)}</Dato>
      </dl>

      {v.descripcion && (
        <section className="mb-8">
          <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">Descripción</h2>
          <p className="whitespace-pre-line">{v.descripcion}</p>
        </section>
      )}

      <Acciones vehiculo={v} sucursales={sucursales.data ?? []} esDueno={esDueno} />
      <Historial id={v.id} nombreSucursal={nombreSucursal} />
    </>
  )
}

function Dato({ nombre, children }: { nombre: string; children: ReactNode }) {
  return (
    <div>
      <dt className="titulo text-[0.6rem] text-apagado">{nombre}</dt>
      <dd>{children}</dd>
    </div>
  )
}

function Fotos({ id }: { id: string }) {
  const fotos = useFotos(id)
  if (!fotos.data?.length) {
    return (
      <div className="mb-6 flex aspect-[16/9] max-h-64 w-full items-center justify-center bg-white">
        <div className="text-center text-apagado">
          <Bandera className="mx-auto mb-2 h-6 text-linea" />
          <p className="text-sm">{fotos.isPending ? 'Cargando fotos…' : 'Sin fotos'}</p>
        </div>
      </div>
    )
  }
  // Una tira que se desliza con el dedo; la portada primero.
  return (
    <div className="-mx-4 mb-6 flex snap-x snap-mandatory gap-2 overflow-x-auto px-4 md:mx-0 md:px-0">
      {fotos.data.map((f, i) => (
        <img
          key={f.id}
          src={f.url}
          alt={i === 0 ? 'Foto de portada' : `Foto ${i + 1}`}
          loading={i === 0 ? 'eager' : 'lazy'}
          className="aspect-[4/3] w-[85%] shrink-0 snap-center bg-white object-cover sm:w-96"
        />
      ))}
    </div>
  )
}

function Costo({ vehiculo: v }: { vehiculo: Vehiculo }) {
  if (!v.costo || !v.moneda_costo) {
    return (
      <Aviso tipo="info">
        <strong>Falta el costo.</strong> Sin él no se calcula la ganancia de la venta. Cargalo en "Editar".
      </Aviso>
    )
  }
  return (
    <p className="mb-8 text-sm">
      <span className="titulo text-[0.6rem] text-apagado">Costo (solo lo ves vos) </span>
      <span className="font-bold">{plata(v.costo, v.moneda_costo)}</span>
    </p>
  )
}

function Acciones({ vehiculo: v, sucursales, esDueno }: { vehiculo: Vehiculo; sucursales: Sucursal[]; esDueno: boolean }) {
  const navegar = useNavigate()
  const avisar = useAvisar()
  const archivar = useArchivar(v.id)
  const borrar = useBorrarDefinitivo(v.id)
  const [trasladando, setTrasladando] = useState(false)
  const error = archivar.error ?? borrar.error
  const puedeTrasladar = TRASLADABLE.includes(v.estado) && sucursales.length > 1
  const puedeArchivar = esDueno && ARCHIVABLE.includes(v.estado)
  // Señado o vendido ya tiene operaciones: la API no lo deja borrar.
  const puedeBorrar = esDueno && v.estado !== 'senado' && v.estado !== 'vendido'

  return (
    <section className="mb-10 space-y-3">
      {error && <Aviso>{error.message}</Aviso>}
      {!EDITABLE.includes(v.estado) && v.estado !== 'retirado' && (
        <p className="text-sm text-apagado">Un vehículo {etiqueta(v.estado).toLowerCase()} no se edita.</p>
      )}
      <div className="flex flex-wrap gap-3">
        {EDITABLE.includes(v.estado) && (
          <Link to={`/panel/stock/${v.id}/editar`} className="titulo inline-flex min-h-12 items-center bg-tinta px-5 text-sm text-white hover:bg-black">
            Editar
          </Link>
        )}
        {puedeTrasladar && !trasladando && (
          <Boton variante="secundario" onClick={() => setTrasladando(true)}>
            Trasladar
          </Boton>
        )}
      </div>
      {trasladando && <Trasladar vehiculo={v} sucursales={sucursales} onListo={() => setTrasladando(false)} />}
      {(puedeArchivar || puedeBorrar) && (
        <div className="flex flex-wrap gap-3 border-t border-linea pt-4">
          {puedeArchivar && (
            <Confirmar
              pregunta="Deja de estar en el stock y en el catálogo. Sus datos e historial quedan."
              cargando={archivar.isPending}
              onConfirmar={() => archivar.mutate(undefined, { onSuccess: () => avisar('Vehículo archivado') })}
            >
              Archivar
            </Confirmar>
          )}
          {puedeBorrar && (
          <Confirmar
            pregunta="Se borra con sus fotos e historial y no se puede recuperar. Es para una carga por error: si ya tuvo operaciones, archivalo."
            cargando={borrar.isPending}
            onConfirmar={() =>
              borrar.mutate(undefined, {
                onSuccess: () => {
                  avisar('Vehículo borrado')
                  navegar('/panel/stock', { replace: true })
                },
              })
            }
          >
            Borrar
          </Confirmar>
          )}
        </div>
      )}
    </section>
  )
}

function Trasladar({ vehiculo: v, sucursales, onListo }: { vehiculo: Vehiculo; sucursales: Sucursal[]; onListo: () => void }) {
  const trasladar = useTrasladar(v.id)
  const avisar = useAvisar()
  const otras = sucursales.filter((s) => s.id !== v.sucursal_id)
  const [destino, setDestino] = useState(otras.length === 1 ? otras[0].id : '')

  return (
    <div className="space-y-4 border-l-4 border-tinta bg-white p-4">
      {trasladar.isError && <Aviso>{trasladar.error.message}</Aviso>}
      <Selector etiqueta="Trasladar a" value={destino} onChange={(e) => setDestino(e.target.value)}>
        <option value="">Elegí la sucursal</option>
        {otras.map((s) => (
          <option key={s.id} value={s.id}>
            {s.nombre}
          </option>
        ))}
      </Selector>
      <div className="flex gap-3">
        <Boton
          disabled={!destino}
          cargando={trasladar.isPending}
          onClick={() =>
            trasladar.mutate(destino, {
              onSuccess: () => {
                avisar('Vehículo trasladado')
                onListo()
              },
            })
          }
        >
          Trasladar
        </Boton>
        <Boton variante="texto" onClick={onListo}>
          Cancelar
        </Boton>
      </div>
    </div>
  )
}

function Historial({ id, nombreSucursal }: { id: string; nombreSucursal: Map<string, string> }) {
  const precios = usePrecios(id)
  const traslados = useTraslados(id)
  const hayPrecios = (precios.data?.length ?? 0) > 0
  const hayTraslados = (traslados.data?.length ?? 0) > 0
  if (!hayPrecios && !hayTraslados) return null

  return (
    <div className="grid gap-8 md:grid-cols-2">
      {hayPrecios && (
        <section>
          <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">Cambios de precio</h2>
          <ul className="divide-y divide-linea text-sm">
            {precios.data!.map((c) => (
              <li key={c.id} className="py-2">
                <p>
                  {plata(c.precio_anterior, c.moneda_anterior)} → <strong>{plata(c.precio_nuevo, c.moneda_nueva)}</strong>
                </p>
                <p className="text-apagado">
                  {fecha(c.fecha)} · {c.usuario_nombre}
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}
      {hayTraslados && (
        <section>
          <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">Traslados</h2>
          <ul className="divide-y divide-linea text-sm">
            {traslados.data!.map((t) => (
              <li key={t.id} className="py-2">
                <p>
                  {nombreSucursal.get(t.sucursal_origen_id) ?? 'Otra sucursal'} → <strong>{nombreSucursal.get(t.sucursal_destino_id) ?? 'Otra sucursal'}</strong>
                </p>
                <p className="text-apagado">
                  {fecha(t.fecha)} · {t.usuario_nombre}
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
