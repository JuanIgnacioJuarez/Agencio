import type { ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useMetricas } from '../../api/metricas'
import type { Metricas as DatosMetricas } from '../../api/tipos'
import { Aviso } from '../../ui/Aviso'
import { Cargando } from '../../ui/Cargando'
import { fecha } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'
import { ancho, dias, montos, nombreMes, PERIODOS } from './datosMetricas'

/** Solo el dueño. Todo separado por moneda; barras simples, sin librería de gráficos. */
export function Metricas() {
  const [params, setParams] = useSearchParams()
  const periodo = PERIODOS.find((p) => p.valor === (params.get('periodo') ?? '')) ?? PERIODOS[0]
  const metricas = useMetricas(periodo.fechas())

  return (
    <>
      <Titulo detalle="Las ganancias y el capital solo los ves vos.">Métricas</Titulo>
      <div role="group" aria-label="Período" className="-mx-4 mb-6 flex gap-2 overflow-x-auto px-4 pb-1 md:mx-0 md:flex-wrap md:px-0">
        {PERIODOS.map((p) => (
          <button
            key={p.valor}
            type="button"
            aria-pressed={p === periodo}
            onClick={() => setParams(p.valor ? { periodo: p.valor } : {}, { replace: true })}
            className={`titulo min-h-9 shrink-0 border-2 border-tinta px-3 text-[0.65rem] ${p === periodo ? 'bg-tinta text-white' : 'bg-white text-tinta'}`}
          >
            {p.texto}
          </button>
        ))}
      </div>
      {metricas.isPending && <Cargando />}
      {metricas.isError && <Aviso>{metricas.error.message}</Aviso>}
      {metricas.data && <Tablero m={metricas.data} />}
    </>
  )
}

function Tablero({ m }: { m: DatosMetricas }) {
  const maxMes = Math.max(...m.por_mes.map((x) => x.vendidos), 0)
  const maxVendedor = Math.max(...m.por_vendedor.map((x) => x.vendidos), 0)

  return (
    <div className="space-y-10">
      <section>
        <p className="mb-3 text-sm text-apagado">
          Del {fecha(m.fecha_desde)} al {fecha(m.fecha_hasta)}
        </p>
        <div className="grid gap-3 sm:grid-cols-3">
          <Cifra nombre="Vendidos">{m.vendidos}</Cifra>
          <Cifra nombre="Ganancia" nota={sinGanancia(m.sin_ganancia)}>
            {montos(m.ganancia)}
          </Cifra>
          <Cifra nombre="Días hasta vender">{dias(m.dias_hasta_vender)}</Cifra>
        </div>
      </section>

      <section>
        <Subtitulo>Por mes</Subtitulo>
        <table className="w-full text-sm">
          <thead className="sr-only">
            <tr>
              <th>Mes</th>
              <th>Vendidos</th>
              <th>Ganancia</th>
            </tr>
          </thead>
          <tbody>
            {m.por_mes.map((x) => (
              <tr key={x.mes} className="border-b border-linea">
                <td className="w-20 py-2 whitespace-nowrap text-apagado">{nombreMes(x.mes)}</td>
                <td className="py-2 pr-3">
                  <Barra valor={x.vendidos} maximo={maxMes} />
                </td>
                <td className="py-2 text-right whitespace-nowrap">
                  {montos(x.ganancia)}
                  {x.sin_ganancia > 0 && <span className="block text-xs text-apagado">{sinGanancia(x.sin_ganancia)}</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <Subtitulo>Por vendedor</Subtitulo>
        {m.por_vendedor.length === 0 ? (
          <p className="text-sm text-apagado">No hubo ventas en este período.</p>
        ) : (
          <ul className="divide-y divide-linea text-sm">
            {m.por_vendedor.map((v) => (
              <li key={v.usuario_id} className="py-3">
                <div className="mb-1 flex justify-between gap-3">
                  <span className="font-bold">{v.nombre}</span>
                  <span className="text-apagado">Facturó {montos(v.facturado)}</span>
                </div>
                <Barra valor={v.vendidos} maximo={maxVendedor} />
                <p className="mt-1">
                  Ganancia: {montos(v.ganancia)}
                  {v.sin_ganancia > 0 && <span className="text-apagado"> · {sinGanancia(v.sin_ganancia)}</span>}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <Subtitulo>Hoy</Subtitulo>
        <div className="grid gap-3 sm:grid-cols-2">
          <Cifra
            nombre="Capital invertido en stock"
            nota={[
              `${m.stock.vehiculos} ${m.stock.vehiculos === 1 ? 'vehículo' : 'vehículos'}, ${dias(m.stock.dias_promedio)} en promedio`,
              m.stock.sin_costo > 0 && `${m.stock.sin_costo} sin costo cargado: el capital queda corto`,
            ]}
          >
            {montos(m.stock.capital_invertido)}
          </Cifra>
          <Cifra
            nombre="Deuda con consignantes"
            nota={[
              m.deuda_consignantes.consignaciones > 0 ? `${m.deuda_consignantes.consignaciones} para liquidar` : 'Nada para liquidar',
              m.deuda_consignantes.sin_calcular > 0 && `${m.deuda_consignantes.sin_calcular} sin calcular todavía`,
            ]}
            enlace={m.deuda_consignantes.consignaciones > 0 ? '/panel/consignaciones?ver=a-liquidar' : undefined}
          >
            {montos(m.deuda_consignantes.total)}
          </Cifra>
        </div>
      </section>
    </div>
  )
}

function sinGanancia(n: number): string | false {
  return n > 0 && (n === 1 ? '1 venta sin ganancia calculada' : `${n} ventas sin ganancia calculada`)
}

function Subtitulo({ children }: { children: ReactNode }) {
  return <h2 className="titulo mb-3 border-b border-tinta pb-1 text-xs">{children}</h2>
}

/** Una cifra grande con su nombre. Las notas explican por qué un número puede quedar corto. */
export function Cifra({ nombre, children, nota, enlace }: { nombre: string; children: ReactNode; nota?: string | false | (string | false)[]; enlace?: string }) {
  const notas = (Array.isArray(nota) ? nota : [nota]).filter(Boolean)
  return (
    <div className="border-t-4 border-tinta bg-white p-4">
      <p className="titulo text-[0.6rem] text-apagado">{nombre}</p>
      <p className="mt-1 text-2xl font-bold break-words">{children}</p>
      {notas.map((n) => (
        <p key={String(n)} className="mt-1 text-xs text-apagado">
          {n}
        </p>
      ))}
      {enlace && (
        <Link to={enlace} className="titulo mt-2 inline-block text-xs underline underline-offset-4">
          Ver →
        </Link>
      )}
    </div>
  )
}

function Barra({ valor, maximo }: { valor: number; maximo: number }) {
  return (
    <div className="flex items-center gap-2">
      <div className="h-3 flex-1 bg-fondo">
        <div className="h-3 bg-tinta" style={{ width: `${ancho(valor, maximo)}%` }} />
      </div>
      <span className="w-6 text-right tabular-nums">{valor}</span>
    </div>
  )
}
