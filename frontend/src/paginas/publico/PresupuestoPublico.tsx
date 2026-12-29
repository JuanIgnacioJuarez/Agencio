import { Link, useParams } from 'react-router'
import { ErrorApi } from '../../api/cliente'
import { usePresupuestoPublico } from '../../api/publico'
import type { ContactoAgencia, DetallePresupuesto, EstadoLink } from '../../api/tipos'
import { Aviso } from '../../ui/Aviso'
import { Cargando } from '../../ui/Cargando'
import { fecha, plata } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'
import { enlaceWhatsApp } from '../../ui/whatsapp'
import { PantallaSimple } from '../PantallaSimple'
import { NOMBRE_PAGO, nombreVehiculo, resumen, useTituloPestana } from './datosPublico'
import { MarcoPublico } from './LayoutPublico'
import { BarraWhatsApp, DondeVerlo, Fotos, Seccion, TablaVehiculo } from './piezas'

/** Lo que ve el cliente cuando abre el link que le mandó el vendedor. */
export function PresupuestoPublico() {
  const { token = '' } = useParams()
  const consulta = usePresupuestoPublico(token)
  const p = consulta.data?.presupuesto
  useTituloPestana(consulta.data && `${p ? `Presupuesto: ${nombreVehiculo(p.vehiculo)}` : 'Presupuesto'} · ${consulta.data.agencia.nombre}`)

  if (consulta.isPending) return <Cargando />
  if (consulta.isError) {
    const noExiste = consulta.error instanceof ErrorApi && consulta.error.status === 404
    return (
      <PantallaSimple>
        <Titulo>{noExiste ? 'No encontramos este presupuesto' : 'No pudimos cargar la página'}</Titulo>
        {noExiste ? <p className="text-apagado">Revisá que el link esté completo o pedíselo de nuevo a la agencia.</p> : <Aviso>{consulta.error.message}</Aviso>}
      </PantallaSimple>
    )
  }
  const { estado, agencia } = consulta.data
  return (
    <MarcoPublico agencia={agencia}>
      {/* El link es privado y lleva el nombre del cliente: que no aparezca en buscadores. */}
      <meta name="robots" content="noindex" />
      {p ? <Detalle p={p} agencia={agencia} aceptado={estado === 'aceptado'} /> : <SinPresupuesto estado={estado} agencia={agencia} />}
    </MarcoPublico>
  )
}

const AVISOS: Record<Exclude<EstadoLink, 'vigente' | 'aceptado'>, [string, string]> = {
  vencido: ['Este presupuesto venció', 'Consultá con la agencia si el precio sigue en pie.'],
  no_disponible: ['Este presupuesto ya no está disponible', 'Escribile a la agencia para ver otras opciones.'],
  pausado: ['Este presupuesto no se puede ver', 'Por ahora, consultá directo con la agencia.'],
}

function SinPresupuesto({ estado, agencia }: { estado: EstadoLink; agencia: ContactoAgencia }) {
  const [titulo, texto] = AVISOS[estado as keyof typeof AVISOS] ?? AVISOS.no_disponible
  const whatsapp = enlaceWhatsApp(agencia.whatsapp, `¡Hola! Quiero consultar por este presupuesto: ${window.location.href}`)
  return (
    <div className="py-16 text-center">
      <h1 className="titulo mb-3 text-xl">{titulo}</h1>
      <p className="mb-6 text-apagado">{texto}</p>
      <div className="flex flex-wrap items-center justify-center gap-x-6 gap-y-3">
        {whatsapp ? (
          <a href={whatsapp} target="_blank" rel="noreferrer" className="titulo inline-flex min-h-12 items-center bg-tinta px-5 text-sm text-white hover:bg-black">
            Escribir por WhatsApp
          </a>
        ) : (
          agencia.whatsapp && <p>WhatsApp: {agencia.whatsapp}</p>
        )}
        {estado !== 'pausado' && (
          <Link to={`/${agencia.slug}`} className="inline-flex min-h-11 items-center text-sm underline underline-offset-4">
            Ver el catálogo
          </Link>
        )}
      </div>
    </div>
  )
}

function Detalle({ p, agencia, aceptado }: { p: DetallePresupuesto; agencia: ContactoAgencia; aceptado: boolean }) {
  const nombre = nombreVehiculo(p.vehiculo)
  const whatsapp = enlaceWhatsApp(agencia.whatsapp, `¡Hola! Vi el presupuesto del ${nombre} y quiero consultar. ${window.location.href}`)
  const precio = plata(p.precio, p.moneda)
  const saldo = plata(p.saldo, p.moneda)

  return (
    <article className={whatsapp ? 'pb-20 lg:pb-0' : ''}>
      <p className="titulo mb-2 text-xs text-apagado">Presupuesto para {p.cliente_nombre}</p>
      <h1 className="titulo text-xl md:text-3xl">{nombre}</h1>
      <p className="mt-1 mb-4 text-apagado">{resumen(p.vehiculo)}</p>

      {p.fotos.length > 0 && <Fotos fotos={p.fotos} nombre={nombre} />}

      <div className="mt-6 grid gap-10 lg:grid-cols-[1fr_20rem]">
        <aside className="self-start border-t-4 border-tinta bg-white p-5 lg:sticky lg:top-6 lg:order-last">
          <p className="titulo text-[0.65rem] text-apagado">Precio</p>
          <p className="text-3xl font-bold">{precio}</p>
          {p.sena && (
            <dl className="mt-4 space-y-2 border-t border-linea pt-4">
              <Renglon dato="Seña entregada" valor={plata(p.sena.monto, p.sena.moneda)} />
              <Renglon dato="Saldo a pagar" valor={saldo} destacado />
            </dl>
          )}
          <p className="mt-4 text-sm">
            {aceptado ? (
              <strong>Presupuesto aceptado</strong>
            ) : (
              <>
                Válido hasta el <strong>{fecha(p.fecha_vencimiento)}</strong>, sujeto a disponibilidad del vehículo.
              </>
            )}
          </p>
          {whatsapp ? (
            <a href={whatsapp} target="_blank" rel="noreferrer" className="titulo mt-4 hidden min-h-12 items-center justify-center bg-tinta px-2 text-center text-xs text-white hover:bg-black lg:flex">
              Consultar por WhatsApp
            </a>
          ) : (
            agencia.whatsapp && <p className="mt-3 text-sm">WhatsApp: {agencia.whatsapp}</p>
          )}
          <p className="mt-4 text-sm text-apagado">
            Te atiende {p.vendedor_nombre}. Emitido el {fecha(p.fecha_emision)}.
          </p>
        </aside>

        <div className="min-w-0 space-y-10">
          {p.pagos.length > 0 && (
            <Seccion titulo="Forma de pago">
              <dl>
                {p.pagos.map((pago, i) => (
                  <div key={i} className="flex justify-between gap-4 border-b border-linea py-3">
                    <dt className="min-w-0">
                      <span className="font-bold">{NOMBRE_PAGO[pago.tipo]}</span>
                      {pago.detalle && !NOMBRE_PAGO[pago.tipo].toLowerCase().includes(pago.detalle.toLowerCase()) && (
                        <span className="block text-sm break-words text-apagado">{pago.detalle}</span>
                      )}
                    </dt>
                    <dd className="shrink-0 tabular-nums">{plata(pago.monto, pago.moneda)}</dd>
                  </div>
                ))}
              </dl>
            </Seccion>
          )}
          {p.cotizacion_usd && <p className="-mt-6 text-sm text-apagado">Cotización del dólar: {plata(p.cotizacion_usd, 'ARS')}</p>}
          {p.observaciones && (
            <Seccion titulo="Observaciones">
              <p className="max-w-prose leading-relaxed break-words whitespace-pre-line">{p.observaciones}</p>
            </Seccion>
          )}
          <TablaVehiculo v={p.vehiculo} />
          <DondeVerlo nombre={p.sucursal_nombre} direccion={p.sucursal_direccion} />
        </div>
      </div>

      {whatsapp && <BarraWhatsApp precio={p.sena ? `Saldo ${saldo}` : precio} enlace={whatsapp} />}
    </article>
  )
}

function Renglon({ dato, valor, destacado = false }: { dato: string; valor: string; destacado?: boolean }) {
  return (
    <div className={`flex justify-between gap-4 ${destacado ? 'text-lg font-bold' : ''}`}>
      <dt>{dato}</dt>
      <dd className="shrink-0">{valor}</dd>
    </div>
  )
}
