import { Link, useSearchParams } from 'react-router'
import { numeroPresupuesto, usePresupuestos } from '../../api/presupuestos'
import type { EstadoPresupuesto, Presupuesto } from '../../api/tipos'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { Boton } from '../../ui/Boton'
import { Cargando } from '../../ui/Cargando'
import { Estado } from '../../ui/Estado'
import { fecha, plata } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'
import { Vacio } from '../../ui/Vacio'

const ESTADOS: { valor: EstadoPresupuesto | ''; texto: string }[] = [
  { valor: '', texto: 'Todos' },
  { valor: 'vigente', texto: 'Vigentes' },
  { valor: 'aceptado', texto: 'Aceptados' },
  { valor: 'rechazado', texto: 'Rechazados' },
  { valor: 'vencido', texto: 'Vencidos' },
]

export function Presupuestos() {
  const [params, setParams] = useSearchParams()
  const estado = (params.get('estado') as EstadoPresupuesto) || undefined
  const presupuestos = usePresupuestos(estado)
  const esDueno = useUsuario().data?.rol === 'dueno'
  const lista = presupuestos.data?.pages.flat() ?? []

  return (
    <>
      <Titulo
        detalle={esDueno ? undefined : 'Los que armaste vos.'}
        accion={
          <Link to="/panel/presupuestos/nuevo" className="titulo inline-flex min-h-11 items-center bg-tinta px-4 text-xs text-white hover:bg-black">
            + Armar
          </Link>
        }
      >
        Presupuestos
      </Titulo>

      <div role="group" aria-label="Estado" className="-mx-4 mb-4 flex gap-2 overflow-x-auto px-4 pb-1 md:mx-0 md:flex-wrap md:px-0">
        {ESTADOS.map((e) => {
          const activo = (estado ?? '') === e.valor
          return (
            <button
              key={e.valor}
              type="button"
              aria-pressed={activo}
              onClick={() => setParams(e.valor ? { estado: e.valor } : {}, { replace: true })}
              className={`titulo min-h-9 shrink-0 border-2 border-tinta px-3 text-[0.65rem] ${activo ? 'bg-tinta text-white' : 'bg-white text-tinta'}`}
            >
              {e.texto}
            </button>
          )
        })}
      </div>

      {presupuestos.isPending && <Cargando />}
      {presupuestos.isError && <Aviso>{presupuestos.error.message}</Aviso>}
      {presupuestos.isSuccess && lista.length === 0 && (
        <Vacio>{estado ? 'No hay presupuestos en ese estado.' : 'Todavía no armaste presupuestos.'}</Vacio>
      )}

      <ul className="space-y-2">
        {lista.map((p) => (
          <li key={p.id}>
            <Fila presupuesto={p} />
          </li>
        ))}
      </ul>

      {presupuestos.hasNextPage && (
        <Boton variante="secundario" className="mt-4 w-full" cargando={presupuestos.isFetchingNextPage} onClick={() => presupuestos.fetchNextPage()}>
          Cargar más
        </Boton>
      )}
    </>
  )
}

function Fila({ presupuesto: p }: { presupuesto: Presupuesto }) {
  return (
    <Link to={`/panel/presupuestos/${p.id}`} className="flex items-start justify-between gap-3 border-t-4 border-tinta bg-white p-3 hover:bg-fondo">
      <div className="min-w-0">
        <p className="titulo truncate text-sm">{p.cliente_nombre}</p>
        <p className="truncate text-sm">{p.vehiculo_nombre}</p>
        <p className="text-xs text-apagado">
          N.º {numeroPresupuesto(p.numero)} · {fecha(p.fecha_emision)}
        </p>
      </div>
      <div className="shrink-0 text-right">
        <p className="font-bold">{plata(p.precio, p.moneda)}</p>
        <Estado estado={p.estado} />
      </div>
    </Link>
  )
}
