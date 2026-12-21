import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import type { PagoVenta, Venta } from '../../api/tipos'
import { useAnularVenta, useDecidirPermuta, useVenta } from '../../api/ventas'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Boton } from '../../ui/Boton'
import { Cargando } from '../../ui/Cargando'
import { Confirmar } from '../../ui/Confirmar'
import { Estado } from '../../ui/Estado'
import { fecha, plata } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'

const TIPOS: Record<PagoVenta['tipo'], string> = {
  contado: 'Efectivo',
  transferencia: 'Transferencia',
  financiado: 'Financiado',
  permuta: 'Permuta',
  sena: 'Seña',
}

export function FichaVenta() {
  const { id = '' } = useParams()
  const venta = useVenta(id)
  const esDueno = useUsuario().data?.rol === 'dueno'
  if (venta.isPending) return <Cargando />
  if (venta.isError) return <Aviso>{venta.error.message}</Aviso>
  const v = venta.data
  const confirmada = v.estado === 'confirmada'

  return (
    <>
      <Link to="/panel/ventas" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Ventas
      </Link>
      <Titulo detalle={`${fecha(v.fecha)} · vendió ${v.vendedor_nombre}`} accion={<Estado estado={v.estado} />}>
        Venta del {v.vehiculo_nombre}
      </Titulo>

      <dl className="mb-8 grid gap-x-6 gap-y-4 sm:grid-cols-2">
        <Dato nombre="Cliente">
          <Link to={`/panel/clientes/${v.cliente_id}`} className="underline underline-offset-4">
            {v.cliente_nombre}
          </Link>
        </Dato>
        <Dato nombre="Vehículo">
          <Link to={`/panel/stock/${v.vehiculo_id}`} className="underline underline-offset-4">
            {v.vehiculo_nombre}
          </Link>
        </Dato>
        {v.presupuesto_id && (
          <Dato nombre="Presupuesto">
            <Link to={`/panel/presupuestos/${v.presupuesto_id}`} className="underline underline-offset-4">
              Ver el presupuesto
            </Link>
          </Dato>
        )}
      </dl>

      <section className="mb-8">
        <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">Cómo pagó</h2>
        <ul className="divide-y divide-linea">
          <li className="flex justify-between gap-4 py-2 font-bold">
            <span>Precio final</span>
            <span className="shrink-0">{plata(v.precio_final, v.moneda)}</span>
          </li>
          {v.pagos.map((p) => (
            <Pago key={p.id} pago={p} venta={v} puedeDecidir={esDueno && confirmada} />
          ))}
        </ul>
        {v.cotizacion_usd && <p className="mt-2 text-sm text-apagado">Cotización del dólar: {plata(v.cotizacion_usd, 'ARS')}</p>}
      </section>

      {esDueno && <Ganancia venta={v} />}
      {esDueno && confirmada && <Anular venta={v} />}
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

function Pago({ pago: p, venta, puedeDecidir }: { pago: PagoVenta; venta: Venta; puedeDecidir: boolean }) {
  // Una permuta sin vehículo y sin destino es la de un consignado que espera al dueño.
  const pendiente = p.tipo === 'permuta' && p.destino_permuta === null && p.vehiculo_permuta_id === null
  return (
    <li className="py-2 text-sm">
      <div className="flex justify-between gap-4">
        <span>{[TIPOS[p.tipo], p.tipo !== 'sena' && p.detalle].filter(Boolean).join(' · ')}</span>
        <span className="shrink-0">{plata(p.monto, p.moneda)}</span>
      </div>
      {p.vehiculo_permuta_id && (
        <Link to={`/panel/stock/${p.vehiculo_permuta_id}`} className="text-apagado underline underline-offset-4">
          Entró al stock: ver el vehículo
        </Link>
      )}
      {p.destino_permuta === 'consignante' && <p className="text-apagado">Queda para el consignante: se descuenta de su liquidación.</p>}
      {pendiente && (puedeDecidir ? <DecidirPermuta ventaId={venta.id} pagoId={p.id} /> : <p className="text-apagado">Pendiente: el dueño decide para quién queda.</p>)}
    </li>
  )
}

function DecidirPermuta({ ventaId, pagoId }: { ventaId: string; pagoId: string }) {
  const decidir = useDecidirPermuta(ventaId)
  const avisar = useAvisar()
  return (
    <div className="mt-2 space-y-2 border-l-4 border-tinta bg-white p-3">
      <p>¿Para quién queda esta permuta? El vehículo vendido era de un consignante.</p>
      {decidir.isError && <Aviso>{decidir.error.message}</Aviso>}
      <div className="flex flex-wrap gap-2">
        <Boton
          disabled={decidir.isPending}
          onClick={() => decidir.mutate({ pagoId, destino: 'agencia' }, { onSuccess: () => avisar('La permuta entró al stock') })}
        >
          Para la agencia
        </Boton>
        <Confirmar
          pregunta="No entra al stock y se le descuenta de la liquidación al consignante. No se puede cambiar."
          cargando={decidir.isPending}
          onConfirmar={() => decidir.mutate({ pagoId, destino: 'consignante' }, { onSuccess: () => avisar('La permuta queda para el consignante') })}
        >
          Para el consignante
        </Confirmar>
      </div>
    </div>
  )
}

function Ganancia({ venta: v }: { venta: Venta }) {
  return (
    <section className="mb-8">
      <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">Ganancia</h2>
      {v.ganancia != null ? (
        <p className={`text-2xl font-bold ${v.ganancia.startsWith('-') ? 'text-error' : ''}`}>{plata(v.ganancia, v.moneda)}</p>
      ) : (
        <p className="text-sm text-apagado">
          No se puede calcular: falta el costo del vehículo, o la cotización del dólar si el costo está en otra moneda.{' '}
          <Link to={`/panel/stock/${v.vehiculo_id}`} className="underline">
            Ver el vehículo
          </Link>
        </p>
      )}
      <p className="mt-1 text-xs text-apagado">Solo la ves vos: los vendedores no ven costos ni ganancias.</p>
    </section>
  )
}

function Anular({ venta: v }: { venta: Venta }) {
  const anular = useAnularVenta(v.id)
  const avisar = useAvisar()
  return (
    <section className="border-t border-linea pt-4">
      {anular.isError && (
        <div className="mb-3">
          <Aviso>{anular.error.message}</Aviso>
        </div>
      )}
      <Confirmar
        pregunta={`El ${v.vehiculo_nombre} vuelve al stock${v.sena_id ? ' señado, con su seña vigente' : ''}. Las permutas que entraron se archivan. La venta queda anulada, no se borra.`}
        cargando={anular.isPending}
        onConfirmar={() => anular.mutate(undefined, { onSuccess: () => avisar('Venta anulada') })}
      >
        Anular la venta
      </Confirmar>
    </section>
  )
}
