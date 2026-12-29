import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useOutletContext, useSearchParams } from 'react-router'
import { CLAVES_FILTRO, useCatalogo, useDestacados, type FiltrosCatalogo } from '../../api/publico'
import type { AgenciaPublica, OrdenCatalogo, VehiculoEnCatalogo } from '../../api/tipos'
import { CARROCERIAS, COMBUSTIBLES } from '../../api/vehiculos'
import { Aviso } from '../../ui/Aviso'
import { Bandera } from '../../ui/Bandera'
import { FotoVehiculo } from '../../ui/FotoVehiculo'
import { Boton } from '../../ui/Boton'
import { Cargando } from '../../ui/Cargando'
import { etiqueta, leerMonto, plata } from '../../ui/formato'
import { Vacio } from '../../ui/Vacio'
import { nombreVehiculo, resumen, useTituloPestana } from './datosPublico'
import { Destacados } from './Destacados'

const ORDENES: { valor: OrdenCatalogo; texto: string }[] = [
  { valor: 'recientes', texto: 'Recién ingresados' },
  { valor: 'precio_menor', texto: 'Menor precio' },
  { valor: 'precio_mayor', texto: 'Mayor precio' },
]

/** Los filtros van en la URL: volver de un vehículo los mantiene y el link se puede mandar. */
export function Catalogo() {
  const agencia = useOutletContext<AgenciaPublica>()
  const [params, setParams] = useSearchParams()
  const filtros: FiltrosCatalogo = {}
  for (const clave of CLAVES_FILTRO) {
    const valor = params.get(clave)
    if (valor) filtros[clave] = valor
  }
  const cantidad = Object.keys(filtros).length
  const orden = ORDENES.find((o) => o.valor === params.get('orden'))?.valor ?? 'recientes'
  const catalogo = useCatalogo(agencia.slug, filtros, orden)
  // Con filtros puestos se va directo a los resultados.
  const destacados = useDestacados(agencia.slug, cantidad === 0)
  useTituloPestana(`${agencia.nombre} · Autos y motos usados`)

  function cambiar(cambios: Record<string, string>) {
    setParams(
      (actuales) => {
        const nuevos = new URLSearchParams(actuales)
        for (const [clave, valor] of Object.entries(cambios)) {
          if (valor) nuevos.set(clave, valor)
          else nuevos.delete(clave)
        }
        return nuevos
      },
      { replace: true, preventScrollReset: true },
    )
  }

  const vehiculos = catalogo.data?.pages.flatMap((p) => p.vehiculos) ?? []
  const total = catalogo.data?.pages[0].total ?? 0
  const variasSucursales = new Set(vehiculos.map((v) => v.sucursal_nombre)).size > 1

  return (
    <>
      <h1 className="sr-only">Catálogo de {agencia.nombre}</h1>
      {cantidad === 0 && Boolean(destacados.data?.length) && <Destacados slug={agencia.slug} vehiculos={destacados.data!} />}

      <Filtros filtros={filtros} marcas={agencia.marcas} cantidad={cantidad} onCambiar={cambiar} />

      <div className="mb-4 flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <h2 className="titulo text-sm" aria-live="polite">
          {catalogo.isSuccess ? (total === 1 ? '1 vehículo' : `${total} vehículos`) : 'Vehículos'}
        </h2>
        <div role="group" aria-label="Orden" className="-mx-4 flex gap-5 overflow-x-auto px-4 [scrollbar-width:none] sm:mx-0 sm:px-0">
          {ORDENES.map((o) => (
            <button
              key={o.valor}
              type="button"
              aria-pressed={orden === o.valor}
              onClick={() => cambiar({ orden: o.valor === 'recientes' ? '' : o.valor })}
              className={`min-h-11 shrink-0 border-b-2 text-sm ${orden === o.valor ? 'border-tinta font-bold' : 'border-transparent text-apagado hover:text-tinta'}`}
            >
              {o.texto}
            </button>
          ))}
        </div>
      </div>

      {catalogo.isPending && <Cargando />}
      {catalogo.isError && <Aviso>{catalogo.error.message}</Aviso>}
      {catalogo.isSuccess && vehiculos.length === 0 && (
        <Vacio>{cantidad > 0 ? 'No hay vehículos con esos filtros.' : 'Por ahora no hay vehículos publicados.'}</Vacio>
      )}
      <ul className={`grid gap-x-6 gap-y-9 transition-opacity sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 ${catalogo.isPlaceholderData ? 'opacity-50' : ''}`}>
        {vehiculos.map((v) => (
          <li key={v.id}>
            <Tarjeta slug={agencia.slug} vehiculo={v} conSucursal={variasSucursales} />
          </li>
        ))}
      </ul>
      {catalogo.hasNextPage && (
        <Boton variante="secundario" className="mt-8 w-full" cargando={catalogo.isFetchingNextPage} onClick={() => catalogo.fetchNextPage()}>
          Ver más vehículos
        </Boton>
      )}
    </>
  )
}

function Tarjeta({ slug, vehiculo: v, conSucursal }: { slug: string; vehiculo: VehiculoEnCatalogo; conSucursal: boolean }) {
  return (
    <Link to={`/${slug}/${v.id}`} className="group block">
      <div className="relative mb-3 flex aspect-[3/2] items-center justify-center overflow-hidden bg-linea">
        {v.portada_url ? <FotoVehiculo url={v.portada_url} tamano="tarjeta" alt="" loading="lazy" className="size-full object-cover" /> : <Bandera className="h-8 text-apagado" />}
        <p className="absolute bottom-0 left-0 bg-tinta px-3 py-1.5 font-bold text-white">{plata(v.precio, v.moneda_precio)}</p>
      </div>
      <h3 className="font-bold group-hover:underline group-hover:underline-offset-4">{nombreVehiculo(v)}</h3>
      <p className="text-sm">{resumen(v)}</p>
      {conSucursal && <p className="text-sm text-apagado">{v.sucursal_nombre}</p>}
    </Link>
  )
}

const LISTA = 'min-h-11 shrink-0 border-2 px-2 text-sm font-bold outline-offset-2'

type PropsFiltros = { filtros: FiltrosCatalogo; marcas: string[]; cantidad: number; onCambiar: (cambios: Record<string, string>) => void }

/** Los más usados a la vista; precio, año y combustible en "Más filtros". */
function Filtros({ filtros: f, marcas, cantidad, onCambiar }: PropsFiltros) {
  const conRango = Boolean(f.precio_min || f.precio_max || f.anio_min || f.anio_max || f.combustible)
  const [abierto, setAbierto] = useState(conRango)
  const carrocerias = f.tipo_vehiculo === 'auto' || f.tipo_vehiculo === 'moto' ? CARROCERIAS[f.tipo_vehiculo] : [...CARROCERIAS.auto, ...CARROCERIAS.moto]

  function lista(clave: keyof FiltrosCatalogo, nombre: string, todas: string, opciones: readonly string[], texto = etiqueta) {
    return (
      <select
        aria-label={nombre}
        value={f[clave] ?? ''}
        // Un sedán no es una moto: al cambiar el tipo, la carrocería se borra.
        onChange={(e) => onCambiar(clave === 'tipo_vehiculo' ? { tipo_vehiculo: e.target.value, carroceria: '' } : { [clave]: e.target.value })}
        className={`${LISTA} ${f[clave] ? 'border-tinta bg-tinta text-white' : 'border-linea bg-white'}`}
      >
        <option value="">{todas}</option>
        {opciones.map((o) => (
          <option key={o} value={o}>
            {texto(o)}
          </option>
        ))}
      </select>
    )
  }

  function aplicar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const datos = new FormData(e.currentTarget)
    const leer = (clave: string) => String(datos.get(clave) ?? '')
    const precio_min = leerMonto(leer('precio_min')) ?? ''
    const precio_max = leerMonto(leer('precio_max')) ?? ''
    onCambiar({
      precio_min,
      precio_max,
      // La moneda solo acompaña a un precio: sola, escondería la mitad del catálogo.
      moneda: precio_min || precio_max ? leer('moneda') : '',
      anio_min: leer('anio_min'),
      anio_max: leer('anio_max'),
      combustible: leer('combustible'),
    })
  }

  return (
    <div className="mb-5">
      <div className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none] md:mx-0 md:flex-wrap md:px-0">
        {lista('marca', 'Marca', 'Marca', marcas, (m) => m)}
        {lista('tipo_vehiculo', 'Tipo', 'Autos y motos', ['auto', 'moto'], (t) => (t === 'auto' ? 'Autos' : 'Motos'))}
        {lista('carroceria', 'Carrocería', 'Carrocería', carrocerias)}
        {lista('transmision', 'Transmisión', 'Transmisión', ['manual', 'automatica'])}
        <button type="button" aria-expanded={abierto} onClick={() => setAbierto(!abierto)} className={`${LISTA} px-3 ${conRango ? 'border-tinta bg-tinta text-white' : 'border-linea bg-white'}`}>
          Precio y más
        </button>
        {cantidad > 0 && (
          <button type="button" onClick={() => onCambiar(Object.fromEntries(CLAVES_FILTRO.map((c) => [c, ''])))} className="min-h-11 shrink-0 px-2 text-sm underline underline-offset-4">
            Limpiar
          </button>
        )}
      </div>
      {abierto && (
        // La clave rearma los campos cuando cambian los filtros (por ejemplo, al limpiar).
        <form key={CLAVES_FILTRO.map((c) => f[c]).join('|')} onSubmit={aplicar} className="mt-3 grid grid-cols-2 items-end gap-4 border-t-4 border-tinta bg-white p-4 md:grid-cols-4 lg:grid-cols-7">
          <Dato nombre="Moneda">
            <select name="moneda" defaultValue={f.moneda ?? 'USD'} className={CAMPO}>
              <option value="USD">Dólares</option>
              <option value="ARS">Pesos</option>
            </select>
          </Dato>
          <Dato nombre="Combustible">
            <select name="combustible" defaultValue={f.combustible ?? ''} className={CAMPO}>
              <option value="">Todos</option>
              {COMBUSTIBLES.map((c) => (
                <option key={c} value={c}>
                  {etiqueta(c)}
                </option>
              ))}
            </select>
          </Dato>
          <Dato nombre="Precio desde">
            <input name="precio_min" inputMode="numeric" defaultValue={f.precio_min} className={CAMPO} />
          </Dato>
          <Dato nombre="Precio hasta">
            <input name="precio_max" inputMode="numeric" defaultValue={f.precio_max} className={CAMPO} />
          </Dato>
          <Dato nombre="Año desde">
            <input name="anio_min" type="number" min={1900} max={2100} defaultValue={f.anio_min} className={CAMPO} />
          </Dato>
          <Dato nombre="Año hasta">
            <input name="anio_max" type="number" min={1900} max={2100} defaultValue={f.anio_max} className={CAMPO} />
          </Dato>
          <Boton type="submit" className="col-span-2 md:col-span-1">
            Aplicar
          </Boton>
        </form>
      )}
    </div>
  )
}

const CAMPO = 'mt-1 block h-11 w-full min-w-0 border-b-2 border-linea bg-transparent outline-none focus:border-tinta'

function Dato({ nombre, children }: { nombre: string; children: ReactNode }) {
  return (
    <label className="block min-w-0 text-xs text-apagado">
      {nombre}
      <span className="text-tinta">{children}</span>
    </label>
  )
}
