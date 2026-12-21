import { useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { useSucursales } from '../../api/agencia'
import type { Sucursal, Vehiculo } from '../../api/tipos'
import {
  ARCHIVABLE,
  EDITABLE,
  SENABLE,
  TRASLADABLE,
  useArchivar,
  useBorrarDefinitivo,
  usePrecios,
  useTrasladar,
  useTraslados,
  useVehiculo,
} from '../../api/vehiculos'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Boton } from '../../ui/Boton'
import { Selector } from '../../ui/Campo'
import { Cargando } from '../../ui/Cargando'
import { Confirmar } from '../../ui/Confirmar'
import { Estado } from '../../ui/Estado'
import { etiqueta, fecha, km, plata } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'
import { useSenaVigente, useVentaDelVehiculo } from '../../api/ventas'
import { useConsignacionDelVehiculo } from '../../api/consignaciones'
import { estadoConsignacion, textoAcuerdo } from '../consignaciones/datosConsignacion'
import { CerrarSena } from '../ventas/VentasYSenas'
import { Descripcion } from './Descripcion'
import { Galeria } from './Galeria'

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
      <Galeria id={v.id} editable={EDITABLE.includes(v.estado)} />
      <Titulo detalle={v.version}>
        {v.marca} {v.modelo}
      </Titulo>

      <div className="mb-8 flex flex-wrap items-center gap-3">
        <p className="text-3xl font-bold">{plata(v.precio, v.moneda_precio)}</p>
        <Estado estado={v.estado} />
      </div>

      {esDueno && v.origen !== 'consignacion' && <Costo vehiculo={v} />}
      {esDueno && v.origen === 'consignacion' && <ConsignacionDelVehiculo id={v.id} />}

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

      <Descripcion vehiculo={v} editable={EDITABLE.includes(v.estado)} />

      {v.estado === 'senado' && <SenaDelVehiculo id={v.id} />}
      {v.estado === 'vendido' && <VentaDelVehiculo id={v.id} />}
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

function Costo({ vehiculo: v }: { vehiculo: Vehiculo }) {
  if (!v.costo || !v.moneda_costo) {
    return (
      <div className="mb-8">
        <Aviso tipo="info">
          <strong>Falta el costo.</strong> Sin él no se calcula la ganancia de la venta. Cargalo en "Editar".
        </Aviso>
      </div>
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
        {['disponible', 'en_preparacion', 'senado'].includes(v.estado) && (
          <Link
            to={`/panel/presupuestos/nuevo?vehiculo=${v.id}`}
            className="titulo inline-flex min-h-12 items-center border-2 border-tinta px-5 text-sm hover:bg-white"
          >
            Presupuestar
          </Link>
        )}
        {SENABLE.includes(v.estado) && (
          <Link
            to={`/panel/ventas/senas/nueva?vehiculo=${v.id}`}
            className="titulo inline-flex min-h-12 items-center border-2 border-tinta px-5 text-sm hover:bg-white"
          >
            Señar
          </Link>
        )}
        {SENABLE.includes(v.estado) && (
          <Link
            to={`/panel/ventas/nueva?vehiculo=${v.id}`}
            className="titulo inline-flex min-h-12 items-center border-2 border-tinta px-5 text-sm hover:bg-white"
          >
            Vender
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

/** Señado: quién señó, cuánto y hasta cuándo, con lo que se puede hacer con la seña. */
function SenaDelVehiculo({ id }: { id: string }) {
  const sena = useSenaVigente(id)
  if (!sena.data) {
    // El vendedor no ve las señas de otros: solo se entera de que está señado.
    return sena.isSuccess ? <p className="mb-6 text-sm text-apagado">Lo señó un cliente de otro vendedor.</p> : null
  }
  const s = sena.data
  return (
    <section className="mb-6 border-l-4 border-tinta bg-white p-4">
      <h2 className="titulo mb-2 text-xs">Seña vigente</h2>
      <p>
        <Link to={`/panel/clientes/${s.cliente_id}`} className="font-bold underline underline-offset-4">
          {s.cliente_nombre}
        </Link>{' '}
        dejó {plata(s.monto, s.moneda)} el {fecha(s.fecha)}.
      </p>
      <p className={`text-sm ${s.vencida ? 'font-bold text-error' : 'text-apagado'}`}>
        {s.vencida ? `Venció el ${fecha(s.fecha_vencimiento)}.` : `Vence el ${fecha(s.fecha_vencimiento)}.`}
      </p>
      <CerrarSena sena={s} />
    </section>
  )
}

/** Solo el dueño: de quién es y el acuerdo, o el aviso de que falta (sin acuerdo no se vende). */
function ConsignacionDelVehiculo({ id }: { id: string }) {
  const consignacion = useConsignacionDelVehiculo(id)
  if (consignacion.isPending) return null
  if (consignacion.isError) return <Aviso>{consignacion.error.message}</Aviso>
  const c = consignacion.data
  if (!c) {
    return (
      <div className="mb-8 flex flex-wrap items-center justify-between gap-3 border-l-4 border-error bg-white p-4">
        <p className="text-sm">
          <strong>Falta el acuerdo de consignación.</strong> Sin él no se puede vender.
        </p>
        <Link
          to={`/panel/consignaciones/nueva?vehiculo=${id}`}
          className="titulo inline-flex min-h-11 items-center bg-tinta px-4 text-xs text-white hover:bg-black"
        >
          Cargar acuerdo
        </Link>
      </div>
    )
  }
  return (
    <div className="mb-8 flex flex-wrap items-center justify-between gap-3 border-l-4 border-tinta bg-white p-4 text-sm">
      <p>
        <span className="titulo text-[0.6rem] text-apagado">Consignación (solo lo ves vos) </span>
        de <strong>{c.consignante_nombre}</strong> · {textoAcuerdo(c)} <Estado estado={estadoConsignacion(c)} />
      </p>
      <Link to={`/panel/consignaciones/${c.id}`} className="font-bold underline underline-offset-4">
        Ver la consignación
      </Link>
    </div>
  )
}

function VentaDelVehiculo({ id }: { id: string }) {
  const venta = useVentaDelVehiculo(id)
  if (!venta.data) return null
  const v = venta.data
  return (
    <p className="mb-6 border-l-4 border-tinta bg-white p-4">
      Vendido a {v.cliente_nombre} el {fecha(v.fecha)} por {plata(v.precio_final, v.moneda)}.{' '}
      <Link to={`/panel/ventas/${v.id}`} className="font-bold underline underline-offset-4">
        Ver la venta
      </Link>
    </p>
  )
}
