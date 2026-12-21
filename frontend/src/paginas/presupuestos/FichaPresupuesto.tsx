import { useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import { useCliente } from '../../api/clientes'
import { numeroPresupuesto, useDescargarPdf, usePresupuesto, useResponder } from '../../api/presupuestos'
import type { Presupuesto } from '../../api/tipos'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Boton } from '../../ui/Boton'
import { Cargando } from '../../ui/Cargando'
import { Confirmar } from '../../ui/Confirmar'
import { Estado } from '../../ui/Estado'
import { etiqueta, fecha, plata } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'
import { numeroWhatsApp } from '../../ui/whatsapp'

export function FichaPresupuesto() {
  const { id = '' } = useParams()
  const presupuesto = usePresupuesto(id)
  if (presupuesto.isPending) return <Cargando />
  if (presupuesto.isError) return <Aviso>{presupuesto.error.message}</Aviso>
  const p = presupuesto.data

  return (
    <>
      <Link to="/panel/presupuestos" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Presupuestos
      </Link>
      <Titulo detalle={`Emitido el ${fecha(p.fecha_emision)} · vale hasta el ${fecha(p.fecha_vencimiento)}`} accion={<Estado estado={p.estado} />}>
        Presupuesto {numeroPresupuesto(p.numero)}
      </Titulo>

      <Compartir presupuesto={p} />

      <dl className="mb-8 grid gap-x-6 gap-y-4 sm:grid-cols-2">
        <Dato nombre="Cliente">
          <Link to={`/panel/clientes/${p.cliente_id}`} className="underline underline-offset-4">
            {p.cliente_nombre}
          </Link>
        </Dato>
        <Dato nombre="Vehículo">
          <Link to={`/panel/stock/${p.vehiculo_id}`} className="underline underline-offset-4">
            {p.vehiculo_nombre}
          </Link>
        </Dato>
      </dl>

      <section className="mb-8">
        <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">Precio</h2>
        <ul className="divide-y divide-linea">
          <Linea texto="Precio" monto={plata(p.precio, p.moneda)} />
          {p.pagos.length > 0
            ? p.pagos.map((pago, i) => (
                <Linea key={i} texto={[etiqueta(pago.tipo), pago.tipo !== 'sena' && pago.detalle].filter(Boolean).join(' · ')} monto={plata(pago.monto, pago.moneda)} apagado />
              ))
            : p.sena && <Linea texto="Seña (se descuenta)" monto={`− ${plata(p.sena.monto, p.sena.moneda)}`} apagado />}
          {p.sena && <Linea texto="Saldo" monto={plata(p.saldo, p.moneda)} />}
        </ul>
        {p.cotizacion_usd && <p className="mt-2 text-sm text-apagado">Cotización del dólar: {plata(p.cotizacion_usd, 'ARS')}</p>}
      </section>

      {p.observaciones && (
        <section className="mb-8">
          <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">Observaciones</h2>
          <p className="whitespace-pre-line">{p.observaciones}</p>
        </section>
      )}

      {(p.estado === 'vigente' || p.estado === 'aceptado') && (
        <section className="mb-8">
          <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">Cerrar el negocio</h2>
          <div className="flex flex-wrap gap-3">
            <Link
              to={`/panel/ventas/nueva?vehiculo=${p.vehiculo_id}&cliente=${p.cliente_id}&presupuesto=${p.id}`}
              className="titulo inline-flex min-h-12 items-center bg-tinta px-5 text-sm text-white hover:bg-black"
            >
              Vender
            </Link>
            {!p.sena && (
              <Link
                to={`/panel/ventas/senas/nueva?vehiculo=${p.vehiculo_id}&cliente=${p.cliente_id}`}
                className="titulo inline-flex min-h-12 items-center border-2 border-tinta px-5 text-sm hover:bg-white"
              >
                Registrar seña
              </Link>
            )}
          </div>
        </section>
      )}
      {p.estado === 'vigente' && <Responder presupuesto={p} />}
      {p.estado === 'vencido' && (
        <Aviso tipo="info">
          Venció. Si el cliente sigue interesado, armá uno nuevo con la fecha de hoy.{' '}
          <Link to={`/panel/presupuestos/nuevo?vehiculo=${p.vehiculo_id}&cliente=${p.cliente_id}`} className="font-bold underline">
            Armar otro
          </Link>
        </Aviso>
      )}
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

function Linea({ texto, monto, apagado = false }: { texto: string; monto: string; apagado?: boolean }) {
  return (
    <li className={`flex justify-between gap-4 py-2 ${apagado ? 'text-sm text-apagado' : 'font-bold'}`}>
      <span>{texto}</span>
      <span className="shrink-0">{monto}</span>
    </li>
  )
}

/**
 * Mandarlo es lo que sigue a armarlo: el PDF y el link van arriba de todo. El link abre
 * el presupuesto online, sin sesión, con su token.
 */
function Compartir({ presupuesto: p }: { presupuesto: Presupuesto }) {
  const pdf = useDescargarPdf(p)
  const avisar = useAvisar()
  const [copiado, setCopiado] = useState(false)
  // Para un vendedor, un cliente que el dueño pasó a otro ya no es visible: el chat se
  // abre sin número y se elige el contacto en WhatsApp.
  const cliente = useCliente(p.cliente_id)
  const nombre = cliente.data?.nombre ?? p.cliente_nombre.split(' ')[0]
  const texto = `Hola ${nombre}, te paso el presupuesto del ${p.vehiculo_nombre}: ${p.link}`
  const numero = numeroWhatsApp(cliente.data?.telefono)
  const whatsapp = `https://wa.me/${numero ?? ''}?text=${encodeURIComponent(texto)}`

  return (
    <section aria-label="Compartir" className="mb-8 space-y-3">
      {pdf.isError && <Aviso>{pdf.error.message}</Aviso>}
      <div className="flex flex-wrap gap-3">
        <a href={whatsapp} target="_blank" rel="noreferrer" className="titulo inline-flex min-h-12 items-center bg-tinta px-5 text-xs text-white hover:bg-black">
          Mandar por WhatsApp
        </a>
        <Boton variante="secundario" cargando={pdf.isPending} onClick={() => pdf.mutate()}>
          Descargar PDF
        </Boton>
        <Boton
          variante="texto"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(p.link)
              setCopiado(true)
              avisar('Link copiado')
            } catch {
              avisar('No se pudo copiar: mantené apretado el link para copiarlo')
            }
          }}
        >
          {copiado ? 'Copiado' : 'Copiar link'}
        </Boton>
      </div>
      <p className="truncate text-xs text-apagado">{p.link}</p>
    </section>
  )
}

function Responder({ presupuesto: p }: { presupuesto: Presupuesto }) {
  const responder = useResponder(p.id)
  const avisar = useAvisar()
  return (
    <section className="mb-8">
      <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">¿Qué respondió el cliente?</h2>
      <p className="mb-3 text-sm text-apagado">Aceptarlo no reserva el vehículo: para eso, cargá la seña.</p>
      {responder.isError && (
        <div className="mb-3">
          <Aviso>{responder.error.message}</Aviso>
        </div>
      )}
      <div className="flex flex-wrap gap-3">
        <Boton
          cargando={responder.isPending && responder.variables === 'aceptar'}
          disabled={responder.isPending}
          onClick={() => responder.mutate('aceptar', { onSuccess: () => avisar('Presupuesto aceptado') })}
        >
          Lo aceptó
        </Boton>
        <Confirmar
          pregunta="¿Lo marcás como rechazado? No se puede volver a vigente."
          cargando={responder.isPending && responder.variables === 'rechazar'}
          onConfirmar={() => responder.mutate('rechazar', { onSuccess: () => avisar('Presupuesto rechazado') })}
        >
          No lo tomó
        </Confirmar>
      </div>
    </section>
  )
}
