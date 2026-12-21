import { Link, useSearchParams } from 'react-router'
import { useConsignaciones, usePorLiquidar, type FiltroConsignaciones } from '../../api/consignaciones'
import type { Consignacion } from '../../api/tipos'
import { useStock } from '../../api/vehiculos'
import { Aviso } from '../../ui/Aviso'
import { Boton } from '../../ui/Boton'
import { Cargando } from '../../ui/Cargando'
import { Estado } from '../../ui/Estado'
import { fecha, plata } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'
import { Vacio } from '../../ui/Vacio'
import { deudaPorConsignante, estadoConsignacion, textoAcuerdo } from './datosConsignacion'

const FILTROS: { valor: string; texto: string; filtro: FiltroConsignaciones; vacio: string }[] = [
  { valor: '', texto: 'Vigentes', filtro: { estado: 'vigente' }, vacio: 'No hay vehículos en consignación.' },
  { valor: 'a-liquidar', texto: 'A liquidar', filtro: { estado: 'vendida', liquidado: false }, vacio: 'No hay nada para liquidar.' },
  { valor: 'liquidadas', texto: 'Liquidadas', filtro: { estado: 'vendida', liquidado: true }, vacio: 'Todavía no liquidaste ninguna.' },
  { valor: 'retiradas', texto: 'Retiradas', filtro: { estado: 'retirada' }, vacio: 'No hay consignaciones retiradas.' },
  { valor: 'todas', texto: 'Todas', filtro: {}, vacio: 'Todavía no hay consignaciones.' },
]

/** Lo que se le debe a cada consignante arriba; abajo, las consignaciones por estado (?ver=). */
export function Consignaciones() {
  const [params, setParams] = useSearchParams()
  const actual = FILTROS.find((f) => f.valor === (params.get('ver') ?? '')) ?? FILTROS[0]

  return (
    <>
      <Titulo
        detalle="Vehículos de terceros que vende la agencia. Solo lo ves vos."
        accion={
          <Link to="/panel/consignaciones/nueva" className="titulo inline-flex min-h-11 items-center bg-tinta px-3 text-xs text-white hover:bg-black">
            + Acuerdo
          </Link>
        }
      >
        Consignaciones
      </Titulo>

      <SinAcuerdo />
      <Deuda />

      <div role="group" aria-label="Estado" className="-mx-4 mb-4 flex gap-2 overflow-x-auto px-4 pb-1 md:mx-0 md:flex-wrap md:px-0">
        {FILTROS.map((f) => (
          <button
            key={f.valor}
            type="button"
            aria-pressed={f === actual}
            onClick={() => setParams(f.valor ? { ver: f.valor } : {}, { replace: true })}
            className={`titulo min-h-9 shrink-0 border-2 border-tinta px-3 text-[0.65rem] ${f === actual ? 'bg-tinta text-white' : 'bg-white text-tinta'}`}
          >
            {f.texto}
          </button>
        ))}
      </div>
      <Lista filtro={actual.filtro} vacio={actual.vacio} />
    </>
  )
}

/** Un consignado sin acuerdo no se puede vender: se listan primero, para cargarlo. */
function SinAcuerdo() {
  const stock = useStock({ sin_acuerdo: true })
  const lista = stock.data?.pages[0] ?? []
  if (lista.length === 0) return null
  return (
    <section className="mb-8 border-l-4 border-error bg-white p-4">
      <h2 className="titulo mb-1 text-xs">Falta el acuerdo</h2>
      <p className="mb-3 text-sm text-apagado">Sin acuerdo, estos vehículos no se pueden vender.</p>
      <ul className="divide-y divide-linea">
        {lista.map((v) => (
          <li key={v.id} className="flex items-center justify-between gap-3 py-2">
            <Link to={`/panel/stock/${v.id}`} className="min-w-0 truncate text-sm hover:underline">
              {v.marca} {v.modelo} {v.anio}
            </Link>
            <Link
              to={`/panel/consignaciones/nueva?vehiculo=${v.id}`}
              className="titulo inline-flex min-h-11 shrink-0 items-center border-2 border-tinta px-3 text-xs hover:bg-fondo"
            >
              Cargar acuerdo
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

function Deuda() {
  const porLiquidar = usePorLiquidar()
  if (porLiquidar.isError) return <Aviso>{porLiquidar.error.message}</Aviso>
  const deudas = deudaPorConsignante(porLiquidar.data ?? [])
  if (deudas.length === 0) return null
  return (
    <section className="mb-8">
      <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">Le debés a</h2>
      <ul className="divide-y divide-linea">
        {deudas.map((d) => (
          <li key={d.id} className="flex items-start justify-between gap-3 py-2">
            <Link to={`/panel/clientes/${d.id}`} className="min-w-0 truncate hover:underline">
              {d.nombre}
            </Link>
            <div className="shrink-0 text-right">
              {d.montos.map((m) => (
                <p key={m} className="font-bold">
                  {m}
                </p>
              ))}
              {d.pendientes > 0 && (
                <p className="text-xs text-apagado">{d.pendientes === 1 ? '1 sin calcular todavía' : `${d.pendientes} sin calcular todavía`}</p>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}

function Lista({ filtro, vacio }: { filtro: FiltroConsignaciones; vacio: string }) {
  const consignaciones = useConsignaciones(filtro)
  const lista = consignaciones.data?.pages.flat() ?? []
  return (
    <>
      {consignaciones.isPending && <Cargando />}
      {consignaciones.isError && <Aviso>{consignaciones.error.message}</Aviso>}
      {consignaciones.isSuccess && lista.length === 0 && <Vacio>{vacio}</Vacio>}
      <ul className="space-y-2">
        {lista.map((c) => (
          <li key={c.id}>
            <Fila consignacion={c} />
          </li>
        ))}
      </ul>
      {consignaciones.hasNextPage && (
        <Boton variante="secundario" className="mt-4 w-full" cargando={consignaciones.isFetchingNextPage} onClick={() => consignaciones.fetchNextPage()}>
          Cargar más
        </Boton>
      )}
    </>
  )
}

function Fila({ consignacion: c }: { consignacion: Consignacion }) {
  return (
    <Link to={`/panel/consignaciones/${c.id}`} className="flex items-start justify-between gap-3 border-t-4 border-tinta bg-white p-3 hover:bg-fondo">
      <div className="min-w-0">
        <p className="titulo truncate text-sm">{c.vehiculo_nombre}</p>
        <p className="truncate text-sm">{c.consignante_nombre}</p>
        <p className="truncate text-xs text-apagado">
          {textoAcuerdo(c)} · desde el {fecha(c.fecha_inicio)}
        </p>
      </div>
      <div className="shrink-0 text-right">
        {c.a_liquidar && c.moneda_a_liquidar && <p className="font-bold">{plata(c.a_liquidar, c.moneda_a_liquidar)}</p>}
        {c.liquidado && c.monto_liquidado && c.moneda_liquidacion && <p className="font-bold">{plata(c.monto_liquidado, c.moneda_liquidacion)}</p>}
        <Estado estado={estadoConsignacion(c)} />
      </div>
    </Link>
  )
}
