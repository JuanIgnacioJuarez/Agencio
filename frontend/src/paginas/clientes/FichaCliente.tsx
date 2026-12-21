import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import { useEquipo } from '../../api/agencia'
import { useCliente, usePresupuestosDe, useSenasDe, useVentasDe } from '../../api/clientes'
import type { Moneda } from '../../api/tipos'
import { useVehiculo } from '../../api/vehiculos'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { Cargando } from '../../ui/Cargando'
import { etiqueta, fecha, plata } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'
import { enlaceWhatsApp } from '../../ui/whatsapp'
import { dniLegible, nombreCompleto } from './datosCliente'

export function FichaCliente() {
  const { id = '' } = useParams()
  const cliente = useCliente(id)
  const esDueno = useUsuario().data?.rol === 'dueno'
  const equipo = useEquipo(esDueno)

  if (cliente.isPending) return <Cargando />
  if (cliente.isError) return <Aviso>{cliente.error.message}</Aviso>
  const c = cliente.data
  const whatsapp = enlaceWhatsApp(c.telefono)
  const atiende = equipo.data && equipo.data.length > 1 ? equipo.data.find((u) => u.id === c.usuario_id)?.nombre : undefined

  return (
    <>
      <Link to="/panel/clientes" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Clientes
      </Link>
      <Titulo
        detalle={[`Cliente desde ${fecha(c.creado_en)}`, atiende && `atiende ${atiende}`].filter(Boolean).join(' · ')}
        accion={
          <Link to={`/panel/clientes/${id}/editar`} className="titulo inline-flex min-h-11 items-center border-2 border-tinta px-4 text-xs hover:bg-white">
            Editar
          </Link>
        }
      >
        {nombreCompleto(c)}
      </Titulo>

      <section className="mb-8">
        <div className="flex flex-wrap gap-3">
          {whatsapp && (
            <a href={whatsapp} target="_blank" rel="noreferrer" className="titulo inline-flex min-h-12 items-center bg-tinta px-5 text-xs text-white hover:bg-black">
              WhatsApp
            </a>
          )}
          {c.telefono && (
            <a href={`tel:${c.telefono.replace(/[^\d+]/g, '')}`} className="titulo inline-flex min-h-12 items-center border-2 border-tinta px-5 text-xs hover:bg-white">
              Llamar
            </a>
          )}
          <Link
            to={`/panel/presupuestos/nuevo?cliente=${c.id}`}
            className="titulo inline-flex min-h-12 items-center border-2 border-tinta px-5 text-xs hover:bg-white"
          >
            Presupuestar
          </Link>
          {c.email && (
            <a href={`mailto:${c.email}`} className="titulo inline-flex min-h-12 items-center border-2 border-tinta px-5 text-xs hover:bg-white">
              Email
            </a>
          )}
        </div>
        {c.telefono && !whatsapp && (
          <p className="mt-2 text-sm text-apagado">Para el botón de WhatsApp, cargá el teléfono con código de área.</p>
        )}
        <dl className="mt-5 grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3">
          <Dato nombre="Teléfono">{c.telefono ?? '—'}</Dato>
          <Dato nombre="DNI">{c.dni ? dniLegible(c.dni) : '—'}</Dato>
          <Dato nombre="Email">{c.email ?? '—'}</Dato>
        </dl>
      </section>

      {c.notas && (
        <section className="mb-8">
          <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">Notas</h2>
          <p className="whitespace-pre-line">{c.notas}</p>
        </section>
      )}

      <Historial clienteId={id} />
    </>
  )
}

function Dato({ nombre, children }: { nombre: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="titulo text-[0.6rem] text-apagado">{nombre}</dt>
      <dd className="break-words">{children}</dd>
    </div>
  )
}

type Linea = { id: string; vehiculoId: string; titulo: string; monto: string; moneda: Moneda; estado: string; fecha: string }

/** Lo que tiene con la agencia: primero lo que pagó, después lo que se le cotizó. */
function Historial({ clienteId }: { clienteId: string }) {
  const ventas = useVentasDe(clienteId)
  const senas = useSenasDe(clienteId)
  const presupuestos = usePresupuestosDe(clienteId)

  return (
    <>
      <Seccion
        titulo="Compras"
        consulta={ventas}
        vacio="Todavía no compró."
        lineas={(ventas.data ?? []).map((v) => ({
          id: v.id,
          vehiculoId: v.vehiculo_id,
          titulo: 'Venta',
          monto: v.precio_final,
          moneda: v.moneda,
          estado: etiqueta(v.estado),
          fecha: v.fecha,
        }))}
      />
      <Seccion
        titulo="Señas"
        consulta={senas}
        vacio="No dejó señas."
        lineas={(senas.data ?? []).map((s) => ({
          id: s.id,
          vehiculoId: s.vehiculo_id,
          titulo: 'Seña',
          monto: s.monto,
          moneda: s.moneda,
          estado: s.estado === 'vigente' && s.vencida ? 'Vencida' : etiqueta(s.estado),
          fecha: s.fecha,
        }))}
      />
      <Seccion
        titulo="Presupuestos"
        consulta={presupuestos}
        vacio="No tiene presupuestos."
        lineas={(presupuestos.data ?? []).map((p) => ({
          id: p.id,
          vehiculoId: p.vehiculo_id,
          titulo: `Presupuesto ${String(p.numero).padStart(4, '0')}`,
          monto: p.precio,
          moneda: p.moneda,
          estado: etiqueta(p.estado),
          fecha: p.fecha_emision,
        }))}
      />
    </>
  )
}

function Seccion({
  titulo,
  consulta,
  vacio,
  lineas,
}: {
  titulo: string
  consulta: { isPending: boolean; error: Error | null }
  vacio: string
  lineas: Linea[]
}) {
  return (
    <section aria-label={titulo} className="mb-8">
      <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">{titulo}</h2>
      {consulta.isPending ? (
        <p className="text-sm text-apagado">Cargando…</p>
      ) : consulta.error ? (
        <Aviso>{consulta.error.message}</Aviso>
      ) : lineas.length === 0 ? (
        <p className="text-sm text-apagado">{vacio}</p>
      ) : (
        <ul className="divide-y divide-linea">
          {lineas.map((l) => (
            <li key={l.id}>
              <Link to={`/panel/stock/${l.vehiculoId}`} className="flex items-start justify-between gap-3 py-3 hover:bg-white">
                <div className="min-w-0">
                  <NombreVehiculo id={l.vehiculoId} />
                  <p className="text-sm text-apagado">
                    {l.titulo} · {fecha(l.fecha)}
                  </p>
                </div>
                <div className="shrink-0 text-right">
                  <p className="font-bold">{plata(l.monto, l.moneda)}</p>
                  <p className="titulo text-[0.6rem] text-apagado">{l.estado}</p>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

/**
 * Las operaciones traen solo el id del vehículo. Un cliente tiene pocas, y la ficha de
 * cada vehículo queda en caché para cuando se toca.
 */
function NombreVehiculo({ id }: { id: string }) {
  const v = useVehiculo(id).data
  return <p className="titulo truncate text-sm">{v ? `${v.marca} ${v.modelo} ${v.anio}` : 'Vehículo'}</p>
}
