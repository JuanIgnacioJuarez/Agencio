import { Link, useSearchParams } from 'react-router'
import type { EstadoSena, EstadoVenta, Sena, Venta } from '../../api/tipos'
import { useCerrarSena, useSenas, useVentas } from '../../api/ventas'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Boton } from '../../ui/Boton'
import { Cargando } from '../../ui/Cargando'
import { Confirmar } from '../../ui/Confirmar'
import { Estado } from '../../ui/Estado'
import { fecha, plata } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'
import { Vacio } from '../../ui/Vacio'

const ESTADOS_VENTA: { valor: EstadoVenta | ''; texto: string }[] = [
  { valor: '', texto: 'Todas' },
  { valor: 'confirmada', texto: 'Confirmadas' },
  { valor: 'anulada', texto: 'Anuladas' },
]
const ESTADOS_SENA: { valor: EstadoSena | ''; texto: string }[] = [
  { valor: '', texto: 'Todas' },
  { valor: 'vigente', texto: 'Vigentes' },
  { valor: 'aplicada', texto: 'Aplicadas' },
  { valor: 'devuelta', texto: 'Devueltas' },
  { valor: 'perdida', texto: 'Perdidas' },
]

/** Ventas y señas en una sola sección: ?ver=senas cambia de pestaña, ?estado= filtra. */
export function VentasYSenas() {
  const [params, setParams] = useSearchParams()
  const verSenas = params.get('ver') === 'senas'
  const estado = params.get('estado') ?? ''
  const esDueno = useUsuario().data?.rol === 'dueno'

  function ir(ver: string, nuevoEstado = '') {
    const nuevos: Record<string, string> = {}
    if (ver) nuevos.ver = ver
    if (nuevoEstado) nuevos.estado = nuevoEstado
    setParams(nuevos, { replace: true })
  }

  return (
    <>
      <Titulo
        detalle={esDueno ? undefined : 'Las que cargaste vos.'}
        accion={
          <div className="flex gap-2">
            <Link to="/panel/ventas/senas/nueva" className="titulo inline-flex min-h-11 items-center border-2 border-tinta px-3 text-xs hover:bg-white">
              + Seña
            </Link>
            <Link to="/panel/ventas/nueva" className="titulo inline-flex min-h-11 items-center bg-tinta px-3 text-xs text-white hover:bg-black">
              + Venta
            </Link>
          </div>
        }
      >
        Ventas y señas
      </Titulo>

      <div role="tablist" className="mb-4 flex border-b-2 border-linea">
        {[
          { ver: '', texto: 'Ventas' },
          { ver: 'senas', texto: 'Señas' },
        ].map((p) => {
          const activa = (p.ver === 'senas') === verSenas
          return (
            <button
              key={p.ver}
              type="button"
              role="tab"
              aria-selected={activa}
              onClick={() => ir(p.ver)}
              className={`titulo -mb-0.5 min-h-11 flex-1 border-b-4 text-xs sm:flex-none sm:px-6 ${activa ? 'border-tinta' : 'border-transparent text-apagado'}`}
            >
              {p.texto}
            </button>
          )
        })}
      </div>

      <Filtros opciones={verSenas ? ESTADOS_SENA : ESTADOS_VENTA} activo={estado} onElegir={(e) => ir(verSenas ? 'senas' : '', e)} />
      {verSenas ? <ListaSenas estado={(estado as EstadoSena) || undefined} /> : <ListaVentas estado={(estado as EstadoVenta) || undefined} />}
    </>
  )
}

function Filtros({ opciones, activo, onElegir }: { opciones: { valor: string; texto: string }[]; activo: string; onElegir: (v: string) => void }) {
  return (
    <div role="group" aria-label="Estado" className="-mx-4 mb-4 flex gap-2 overflow-x-auto px-4 pb-1 md:mx-0 md:flex-wrap md:px-0">
      {opciones.map((o) => (
        <button
          key={o.valor}
          type="button"
          aria-pressed={activo === o.valor}
          onClick={() => onElegir(o.valor)}
          className={`titulo min-h-9 shrink-0 border-2 border-tinta px-3 text-[0.65rem] ${activo === o.valor ? 'bg-tinta text-white' : 'bg-white text-tinta'}`}
        >
          {o.texto}
        </button>
      ))}
    </div>
  )
}

function ListaVentas({ estado }: { estado?: EstadoVenta }) {
  const ventas = useVentas(estado)
  const esDueno = useUsuario().data?.rol === 'dueno'
  const lista = ventas.data?.pages.flat() ?? []
  return (
    <>
      {ventas.isPending && <Cargando />}
      {ventas.isError && <Aviso>{ventas.error.message}</Aviso>}
      {ventas.isSuccess && lista.length === 0 && <Vacio>{estado ? 'No hay ventas en ese estado.' : 'Todavía no hay ventas.'}</Vacio>}
      <ul className="space-y-2">
        {lista.map((v) => (
          <li key={v.id}>
            <FilaVenta venta={v} conVendedor={esDueno} />
          </li>
        ))}
      </ul>
      {ventas.hasNextPage && (
        <Boton variante="secundario" className="mt-4 w-full" cargando={ventas.isFetchingNextPage} onClick={() => ventas.fetchNextPage()}>
          Cargar más
        </Boton>
      )}
    </>
  )
}

function FilaVenta({ venta: v, conVendedor }: { venta: Venta; conVendedor: boolean }) {
  return (
    <Link to={`/panel/ventas/${v.id}`} className="flex items-start justify-between gap-3 border-t-4 border-tinta bg-white p-3 hover:bg-fondo">
      <div className="min-w-0">
        <p className="titulo truncate text-sm">{v.vehiculo_nombre}</p>
        <p className="truncate text-sm">{v.cliente_nombre}</p>
        <p className="truncate text-xs text-apagado">{[fecha(v.fecha), conVendedor && `vendió ${v.vendedor_nombre}`].filter(Boolean).join(' · ')}</p>
      </div>
      <div className="shrink-0 text-right">
        <p className="font-bold">{plata(v.precio_final, v.moneda)}</p>
        <Estado estado={v.estado} />
      </div>
    </Link>
  )
}

function ListaSenas({ estado }: { estado?: EstadoSena }) {
  const senas = useSenas(estado)
  const lista = senas.data?.pages.flat() ?? []
  return (
    <>
      {senas.isPending && <Cargando />}
      {senas.isError && <Aviso>{senas.error.message}</Aviso>}
      {senas.isSuccess && lista.length === 0 && <Vacio>{estado ? 'No hay señas en ese estado.' : 'Todavía no hay señas.'}</Vacio>}
      <ul className="space-y-2">
        {lista.map((s) => (
          <li key={s.id}>
            <FilaSena sena={s} />
          </li>
        ))}
      </ul>
      {senas.hasNextPage && (
        <Boton variante="secundario" className="mt-4 w-full" cargando={senas.isFetchingNextPage} onClick={() => senas.fetchNextPage()}>
          Cargar más
        </Boton>
      )}
    </>
  )
}

function FilaSena({ sena: s }: { sena: Sena }) {
  return (
    <div className="border-t-4 border-tinta bg-white p-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <Link to={`/panel/stock/${s.vehiculo_id}`} className="titulo block truncate text-sm hover:underline">
            {s.vehiculo_nombre}
          </Link>
          <Link to={`/panel/clientes/${s.cliente_id}`} className="block truncate text-sm hover:underline">
            {s.cliente_nombre}
          </Link>
          <p className="text-xs text-apagado">
            {fecha(s.fecha)}
            {s.estado === 'vigente' && ` · vence el ${fecha(s.fecha_vencimiento)}`}
          </p>
        </div>
        <div className="shrink-0 text-right">
          <p className="font-bold">{plata(s.monto, s.moneda)}</p>
          <Estado estado={s.estado === 'vigente' && s.vencida ? 'vencida' : s.estado} />
        </div>
      </div>
      {s.estado === 'vigente' && <CerrarSena sena={s} />}
    </div>
  )
}

/**
 * Cerrar una seña libera el vehículo y no tiene vuelta atrás: las dos opciones piden
 * confirmar. Se usa también en la ficha del vehículo.
 */
export function CerrarSena({ sena: s }: { sena: Sena }) {
  const cerrar = useCerrarSena()
  const avisar = useAvisar()
  return (
    <div className="mt-3 space-y-2 border-t border-linea pt-3">
      {cerrar.isError && <Aviso>{cerrar.error.message}</Aviso>}
      <div className="flex flex-wrap gap-2">
        <Link
          to={`/panel/ventas/nueva?vehiculo=${s.vehiculo_id}&cliente=${s.cliente_id}`}
          className="titulo inline-flex min-h-12 items-center bg-tinta px-5 text-sm text-white hover:bg-black"
        >
          Vender
        </Link>
        <Confirmar
          pregunta={`¿Le devolviste ${plata(s.monto, s.moneda)}? El vehículo vuelve a estar disponible.`}
          cargando={cerrar.isPending && cerrar.variables?.como === 'devolver'}
          onConfirmar={() => cerrar.mutate({ id: s.id, como: 'devolver' }, { onSuccess: () => avisar('Seña devuelta') })}
        >
          Devolver
        </Confirmar>
        <Confirmar
          pregunta="¿El cliente desistió? La agencia se queda con la seña y el vehículo vuelve a estar disponible."
          cargando={cerrar.isPending && cerrar.variables?.como === 'perder'}
          onConfirmar={() => cerrar.mutate({ id: s.id, como: 'perder' }, { onSuccess: () => avisar('Seña perdida') })}
        >
          La perdió
        </Confirmar>
      </div>
    </div>
  )
}
