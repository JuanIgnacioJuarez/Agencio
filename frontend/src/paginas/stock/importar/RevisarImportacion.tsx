import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import {
  useBorrarImportacion,
  useCambiarFilas,
  useConfirmarImportacion,
  useImportacion,
  useInterpretar,
  useRecargarImportacion,
} from '../../../api/importaciones'
import type { AvanceImportacion, FilaImportacion, Importacion } from '../../../api/tipos'
import { Aviso } from '../../../ui/Aviso'
import { useAvisar } from '../../../ui/avisos'
import { Boton } from '../../../ui/Boton'
import { Opciones } from '../../../ui/Campo'
import { Cargando } from '../../../ui/Cargando'
import { Confirmar } from '../../../ui/Confirmar'
import { etiqueta, km, plata } from '../../../ui/formato'
import { Titulo } from '../../../ui/Titulo'
import { Vacio } from '../../../ui/Vacio'
import { faltantes, grupoDe, nombreCampo, nombreFila, type Faltante, type Grupo } from './datosImportacion'

export function RevisarImportacion() {
  const { id = '' } = useParams()
  const importacion = useImportacion(id)
  if (importacion.isPending) return <Cargando />
  if (importacion.isError) return <Aviso>{importacion.error.message}</Aviso>
  const i = importacion.data
  return (
    <>
      <Link to="/panel/stock/importar" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Importar Excel
      </Link>
      <Titulo detalle={i.archivo}>Revisar la importación</Titulo>
      {i.pendientes > 0 ? <Leyendo id={i.id} total={i.total} pendientes={i.pendientes} /> : <Revision i={i} />}
    </>
  )
}

/** Pide las tandas de a una hasta terminar. Si se cierra la página, después sigue desde ahí. */
function Leyendo({ id, total, pendientes }: { id: string; total: number; pendientes: number }) {
  const { mutate, isError, error } = useInterpretar(id)
  const recargar = useRecargarImportacion(id)
  const [quedan, setQuedan] = useState(pendientes)
  const alAvanzar = (avance: AvanceImportacion) => {
    setQuedan(avance.pendientes)
    if (avance.pendientes === 0) void recargar()
  }
  const pedida = useRef<number | null>(null)

  useEffect(() => {
    // Una sola vez por tanda: cada pedido repetido sería una llamada de más a la IA.
    if (quedan === 0 || pedida.current === quedan) return
    pedida.current = quedan
    mutate(undefined, { onSuccess: alAvanzar })
  })

  const leidos = total - quedan
  return (
    <section className="bg-white p-5">
      <p className="mb-3" role="status">
        {isError ? `Se leyeron ${leidos} de ${total}.` : `Leyendo los vehículos: ${leidos} de ${total}…`}
      </p>
      <div className="h-3 bg-linea">
        <div className="h-full bg-tinta transition-[width] duration-500" style={{ width: `${(leidos / total) * 100}%` }} />
      </div>
      {isError ? (
        <div className="mt-4 space-y-4">
          <Aviso>{error.message}</Aviso>
          <Boton
            variante="secundario"
            onClick={() => mutate(undefined, { onSuccess: alAvanzar })}
          >
            Seguir leyendo
          </Boton>
        </div>
      ) : (
        <p className="mt-3 text-sm text-apagado">Unos segundos cada 15 vehículos. Si salís, después seguís desde acá.</p>
      )}
    </section>
  )
}

const PESTANAS: { valor: Grupo; texto: string; vacio: string }[] = [
  { valor: 'incompletas', texto: 'Por completar', vacio: 'No falta completar nada.' },
  { valor: 'listas', texto: 'Listos', vacio: 'Todavía no hay vehículos listos para cargar.' },
  { valor: 'afuera', texto: 'Afuera', vacio: 'No dejaste ninguno afuera.' },
  { valor: 'cargadas', texto: 'Cargados', vacio: 'Todavía no se cargó ninguno.' },
]

function Revision({ i }: { i: Importacion }) {
  const [params, setParams] = useSearchParams()
  const grupos: Record<Grupo, FilaImportacion[]> = { incompletas: [], listas: [], afuera: [], cargadas: [] }
  for (const f of i.filas) grupos[grupoDe(f)].push(f)
  const pedida = PESTANAS.find((p) => p.valor === params.get('ver'))
  const actual = pedida ?? (grupos.incompletas.length > 0 || grupos.listas.length === 0 ? PESTANAS[0] : PESTANAS[1])
  const [marcadas, setMarcadas] = useState<ReadonlySet<string>>(new Set())
  const borrar = useBorrarImportacion()
  const navegar = useNavigate()
  const filas = grupos[actual.valor]

  function marcar(id: string) {
    const nuevas = new Set(marcadas)
    if (!nuevas.delete(id)) nuevas.add(id)
    setMarcadas(nuevas)
  }

  return (
    <>
      {i.avisos.map((a) => (
        <div key={a} className="mb-4">
          <Aviso tipo="info">{a}</Aviso>
        </div>
      ))}
      <details className="mb-6 bg-white p-3 text-sm">
        <summary className="titulo cursor-pointer text-xs">Cómo se leyó cada columna</summary>
        <dl className="mt-3 grid gap-x-6 gap-y-1 sm:grid-cols-2">
          {i.columnas.map((c, n) => (
            <div key={n} className="flex justify-between gap-3 border-b border-linea py-1">
              <dt className="min-w-0 truncate">{c.titulo || '(sin título)'}</dt>
              <dd className={`shrink-0 ${c.campo === 'ignorar' ? 'text-apagado' : 'font-bold'}`}>{NOMBRE_COLUMNA[c.campo] ?? etiqueta(nombreCampo(c.campo))}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-3 text-apagado">Si alguna está mal, corregí el título en tu Excel y volvé a subirlo.</p>
      </details>

      {grupos.listas.length > 0 && <Cargar id={i.id} cantidad={grupos.listas.length} faltan={grupos.incompletas.length} />}

      <div role="group" aria-label="Qué filas ver" className="-mx-4 mb-4 flex gap-2 overflow-x-auto px-4 [scrollbar-width:none] md:mx-0 md:px-0">
        {PESTANAS.filter((p) => p.valor !== 'cargadas' || grupos.cargadas.length > 0).map((p) => (
          <button
            key={p.valor}
            type="button"
            aria-pressed={p === actual}
            onClick={() => {
              setMarcadas(new Set())
              setParams({ ver: p.valor }, { replace: true })
            }}
            className={`titulo min-h-11 shrink-0 border-2 border-tinta px-3 text-[0.65rem] ${p === actual ? 'bg-tinta text-white' : 'bg-white'}`}
          >
            {p.texto} · {grupos[p.valor].length}
          </button>
        ))}
      </div>

      {actual.valor === 'incompletas' && <CompletarJuntas id={i.id} filas={filas} marcadas={marcadas} onListo={() => setMarcadas(new Set())} />}
      {filas.length === 0 && <Vacio>{actual.vacio}</Vacio>}
      <ul className="space-y-3">
        {filas.map((f) => (
          <li key={f.id}>
            <Fila id={i.id} fila={f} marcada={marcadas.has(f.id)} onMarcar={actual.valor === 'incompletas' ? () => marcar(f.id) : undefined} />
          </li>
        ))}
      </ul>

      <div className="mt-10 border-t border-linea pt-5">
        {borrar.isError && <Aviso>{borrar.error.message}</Aviso>}
        <Confirmar
          pregunta={i.importadas > 0 ? 'Se borra lo que quedó sin cargar. Los vehículos ya cargados siguen en el stock.' : 'Se borra esta revisión. Vas a tener que subir el archivo de nuevo.'}
          cargando={borrar.isPending}
          onConfirmar={() => borrar.mutate(i.id, { onSuccess: () => navegar('/panel/stock/importar', { replace: true }) })}
        >
          Descartar la importación
        </Confirmar>
      </div>
    </>
  )
}

const NOMBRE_COLUMNA: Record<string, string> = {
  vehiculo: 'Varios datos juntos',
  version: 'Versión',
  patente: 'Patente',
  costo: 'Costo',
  recibe_permuta: 'Toma permuta',
  sucursal: 'Sucursal',
  estado: 'Estado',
  ignorar: 'No se usa',
}

function Cargar({ id, cantidad, faltan }: { id: string; cantidad: number; faltan: number }) {
  const confirmar = useConfirmarImportacion(id)
  const avisar = useAvisar()
  const navegar = useNavigate()
  const [estado, setEstado] = useState<'en_preparacion' | 'disponible'>('en_preparacion')
  const vehiculos = cantidad === 1 ? '1 vehículo' : `${cantidad} vehículos`
  return (
    <section className="mb-8 border-t-4 border-tinta bg-white p-4">
      <h2 className="mb-1 font-bold">{cantidad === 1 ? '1 vehículo listo para cargar' : `${vehiculos} listos para cargar`}</h2>
      {faltan > 0 && <p className="mb-3 text-sm text-apagado">{faltan === 1 ? 'El otro queda acá hasta que lo completes.' : `Los otros ${faltan} quedan acá hasta que los completes.`}</p>}
      <div className="my-4 max-w-md">
        <Opciones
          etiqueta="Entran como"
          name="estado"
          opciones={[
            { valor: 'en_preparacion', texto: 'En preparación' },
            { valor: 'disponible', texto: 'Disponibles' },
          ]}
          onChange={(e) => setEstado(e.target.value as typeof estado)}
          elegida={estado}
        />
        <p className="mt-2 text-sm text-apagado">
          {estado === 'disponible' ? 'Se publican ya en tu catálogo, aunque no tengan fotos.' : 'No se publican hasta que los pases a Disponible. Conviene, para subirles las fotos antes.'}
        </p>
      </div>
      {confirmar.isError && (
        <div className="mb-4">
          <Aviso>{confirmar.error.message}</Aviso>
        </div>
      )}
      <Boton
        className="w-full sm:w-auto"
        cargando={confirmar.isPending}
        onClick={() =>
          confirmar.mutate(estado, {
            onSuccess: ({ cargados, quedan }) => {
              avisar(cargados === 1 ? '1 vehículo cargado' : `${cargados} vehículos cargados`)
              if (quedan === 0) navegar(`/panel/stock?estado=${estado}`, { replace: true })
            },
          })
        }
      >
        Cargar {vehiculos}
      </Boton>
    </section>
  )
}

/** "A 12 les falta el combustible": se elige una vez para todas, o para las marcadas. */
function CompletarJuntas({ id, filas, marcadas, onListo }: { id: string; filas: FilaImportacion[]; marcadas: ReadonlySet<string>; onListo: () => void }) {
  const lista = faltantes(filas)
  if (lista.length === 0) return null
  return (
    <section className="mb-6 border-l-4 border-tinta bg-white p-4">
      <h2 className="titulo mb-1 text-xs">Completar varios juntos</h2>
      <p className="mb-4 text-sm text-apagado">Marcá algunos abajo para cambiar solo esos. Lo que ya tiene el dato no se toca.</p>
      <ul className="space-y-3">
        {lista.map((f) => (
          <CompletarCampo key={f.clave} id={id} faltante={f} marcadas={marcadas} onListo={onListo} />
        ))}
      </ul>
    </section>
  )
}

function CompletarCampo({ id, faltante: f, marcadas, onListo }: { id: string; faltante: Faltante; marcadas: ReadonlySet<string>; onListo: () => void }) {
  const cambiar = useCambiarFilas(id)
  const [valor, setValor] = useState('')
  const ids = marcadas.size > 0 ? f.ids.filter((i) => marcadas.has(i)) : f.ids
  return (
    <li>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <p className="w-full text-sm sm:w-56">
          Falta <strong>{f.nombre}</strong> en {f.ids.length}
        </p>
        <select aria-label={`Completar ${f.nombre}`} value={valor} onChange={(e) => setValor(e.target.value)} className="min-h-11 min-w-0 flex-1 border-2 border-linea bg-white px-2 sm:max-w-48">
          <option value="">Elegí</option>
          {f.opciones.map((o) => (
            <option key={o.valor} value={o.valor}>
              {o.texto}
            </option>
          ))}
        </select>
        <Boton
          variante="secundario"
          className="min-h-11 px-3 text-xs"
          disabled={!valor || ids.length === 0}
          cargando={cambiar.isPending}
          onClick={() => cambiar.mutate({ ids, datos: { [f.campo]: valor } }, { onSuccess: onListo })}
        >
          Poner en {ids.length}
        </Boton>
      </div>
      {cambiar.isError && <Aviso>{cambiar.error.message}</Aviso>}
    </li>
  )
}

function Fila({ id, fila: f, marcada, onMarcar }: { id: string; fila: FilaImportacion; marcada: boolean; onMarcar?: () => void }) {
  const cambiar = useCambiarFilas(id)
  const d = f.datos
  const nombre = nombreFila(f)
  const costo = d?.costo != null && d.moneda_costo ? `Costo ${plata(String(d.costo), d.moneda_costo)}` : null
  const detalle = d && [d.version, d.kilometraje != null && km(d.kilometraje), ...[d.combustible, d.transmision, d.carroceria, d.color].map((x) => x && etiqueta(x)), d.patente]
  return (
    <article className="border-t-4 border-tinta bg-white p-3">
      <div className="flex gap-3">
        {onMarcar && <input type="checkbox" checked={marcada} onChange={onMarcar} aria-label={`Marcar ${nombre}`} className="mt-1 size-5 shrink-0 cursor-pointer accent-tinta" />}
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-baseline justify-between gap-x-4">
            <h3 className="font-bold">{nombre}</h3>
            {d?.precio != null && (
              <p className="font-bold">{d.moneda_precio ? plata(String(d.precio), d.moneda_precio) : `${plata(String(d.precio), 'ARS').replace('$ ', '')} (sin moneda)`}</p>
            )}
          </div>
          {detalle && <p className="text-sm">{detalle.filter(Boolean).join(' · ')}</p>}
          {costo && <p className="text-sm text-apagado">{costo}</p>}
          {f.faltan.length > 0 && <p className="mt-1 text-sm font-bold text-error">Falta: {f.faltan.map(nombreCampo).join(', ')}</p>}
          {f.repetida && <p className="mt-1 text-sm font-bold text-error">{f.repetida}</p>}
          {f.avisos.map((a) => (
            <p key={a} className="mt-1 text-sm">
              ⚠ {a}
            </p>
          ))}
          <p className="mt-2 text-xs break-words text-apagado">
            Fila {f.numero}: {f.original.map((c) => (c.titulo ? `${c.titulo}: ${c.valor}` : c.valor)).join(' | ')}
          </p>
          {cambiar.isError && <Aviso>{cambiar.error.message}</Aviso>}
          {f.estado !== 'importada' && (
            <div className="mt-1 flex gap-4">
              {f.estado === 'en_revision' && (
                <Link to={`/panel/stock/importar/${id}/${f.id}`} aria-label={`Editar ${nombre}`} className="titulo inline-flex min-h-11 items-center text-xs underline underline-offset-4">
                  Editar
                </Link>
              )}
              <Boton
                variante="texto"
                className="min-h-11 px-0 text-xs"
                cargando={cambiar.isPending}
                aria-label={`${f.estado === 'descartada' ? 'Recuperar' : 'Dejar afuera'} ${nombre}`}
                onClick={() => cambiar.mutate({ ids: [f.id], descartar: f.estado !== 'descartada' })}
              >
                {f.estado === 'descartada' ? 'Recuperar' : 'Dejar afuera'}
              </Boton>
            </div>
          )}
        </div>
      </div>
    </article>
  )
}
