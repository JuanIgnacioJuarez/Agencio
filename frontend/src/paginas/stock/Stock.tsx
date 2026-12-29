import { useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useSucursales } from '../../api/agencia'
import type { EstadoVehiculo, TipoVehiculo, Vehiculo } from '../../api/tipos'
import { useStock, type FiltrosStock } from '../../api/vehiculos'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { Bandera } from '../../ui/Bandera'
import { FotoVehiculo } from '../../ui/FotoVehiculo'
import { Boton } from '../../ui/Boton'
import { Cargando } from '../../ui/Cargando'
import { Estado } from '../../ui/Estado'
import { km, plata } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'
import { Vacio } from '../../ui/Vacio'

const ESTADOS: { valor: EstadoVehiculo | ''; texto: string }[] = [
  { valor: '', texto: 'En stock' },
  { valor: 'disponible', texto: 'Disponibles' },
  { valor: 'senado', texto: 'Señados' },
  { valor: 'en_preparacion', texto: 'En preparación' },
  { valor: 'vendido', texto: 'Vendidos' },
  { valor: 'retirado', texto: 'Archivados' },
]

const ESPERA_BUSQUEDA_MS = 300

/**
 * Los filtros viven en la URL (?buscar=gol&estado=disponible): al entrar a un vehículo y
 * volver, la lista sigue como estaba, y se puede mandar el link filtrado.
 */
export function Stock() {
  const [params, setParams] = useSearchParams()
  const filtros: FiltrosStock = {
    buscar: params.get('buscar') ?? undefined,
    estado: (params.get('estado') as EstadoVehiculo) || undefined,
    sucursal_id: params.get('sucursal') ?? undefined,
    tipo_vehiculo: (params.get('tipo') as TipoVehiculo) || undefined,
  }
  const stock = useStock(filtros)
  const sucursales = useSucursales()
  const esDueno = useUsuario().data?.rol === 'dueno'
  const [texto, setTexto] = useState(filtros.buscar ?? '')
  const espera = useRef<ReturnType<typeof setTimeout>>(undefined)

  function filtrar(clave: string, valor: string) {
    setParams(
      (actuales) => {
        const nuevos = new URLSearchParams(actuales)
        if (valor) nuevos.set(clave, valor)
        else nuevos.delete(clave)
        return nuevos
      },
      { replace: true },
    )
  }

  const vehiculos = stock.data?.pages.flat() ?? []
  const nombreSucursal = new Map(sucursales.data?.map((s) => [s.id, s.nombre]))
  const variasSucursales = (sucursales.data?.length ?? 0) > 1
  const hayFiltros = Boolean(filtros.buscar || filtros.estado || filtros.sucursal_id || filtros.tipo_vehiculo)

  return (
    <>
      <Titulo
        accion={
          <div className="flex gap-2">
            {esDueno && (
              <Link to="/panel/stock/importar" className="titulo inline-flex min-h-11 items-center border-2 border-tinta bg-white px-3 text-xs hover:bg-fondo">
                Importar<span className="hidden sm:inline">&nbsp;Excel</span>
              </Link>
            )}
            <Link to="/panel/stock/nuevo" className="titulo inline-flex min-h-11 items-center bg-tinta px-4 text-xs text-white hover:bg-black">
              + Cargar
            </Link>
          </div>
        }
      >
        Stock
      </Titulo>

      <div className="mb-4 space-y-3">
        <input
          type="search"
          value={texto}
          onChange={(e) => {
            const nuevo = e.target.value
            setTexto(nuevo)
            // Busca cuando se deja de escribir, no en cada letra.
            clearTimeout(espera.current)
            espera.current = setTimeout(() => filtrar('buscar', nuevo.trim()), ESPERA_BUSQUEDA_MS)
          }}
          placeholder="Buscar: marca, modelo, patente o año"
          aria-label="Buscar en el stock"
          enterKeyHint="search"
          className="block w-full border-2 border-tinta bg-white px-3 py-3 outline-none placeholder:text-apagado focus:border-black"
        />
        <div role="group" aria-label="Estado" className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 md:mx-0 md:flex-wrap md:px-0">
          {ESTADOS.map((e) => {
            const activo = (filtros.estado ?? '') === e.valor
            return (
              <button
                key={e.valor}
                type="button"
                aria-pressed={activo}
                onClick={() => filtrar('estado', e.valor)}
                className={`titulo min-h-9 shrink-0 border-2 border-tinta px-3 text-[0.65rem] ${activo ? 'bg-tinta text-white' : 'bg-white text-tinta'}`}
              >
                {e.texto}
              </button>
            )
          })}
        </div>
        <div className="flex gap-3">
          <select
            aria-label="Tipo"
            value={filtros.tipo_vehiculo ?? ''}
            onChange={(e) => filtrar('tipo', e.target.value)}
            className="min-h-10 flex-1 border-b-2 border-linea bg-transparent text-sm outline-none focus:border-tinta"
          >
            <option value="">Autos y motos</option>
            <option value="auto">Solo autos</option>
            <option value="moto">Solo motos</option>
          </select>
          {variasSucursales && (
            <select
              aria-label="Sucursal"
              value={filtros.sucursal_id ?? ''}
              onChange={(e) => filtrar('sucursal', e.target.value)}
              className="min-h-10 flex-1 border-b-2 border-linea bg-transparent text-sm outline-none focus:border-tinta"
            >
              <option value="">Todas las sucursales</option>
              {sucursales.data?.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.nombre}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {stock.isPending && <Cargando />}
      {stock.isError && <Aviso>{stock.error.message}</Aviso>}
      {stock.isSuccess && vehiculos.length === 0 && (
        <Vacio>{hayFiltros ? 'No hay vehículos con esos filtros.' : 'Todavía no cargaste vehículos.'}</Vacio>
      )}

      <ul className="space-y-3">
        {vehiculos.map((v) => (
          <li key={v.id}>
            <Fila vehiculo={v} sucursal={variasSucursales ? nombreSucursal.get(v.sucursal_id) : undefined} />
          </li>
        ))}
      </ul>

      {stock.hasNextPage && (
        <Boton variante="secundario" className="mt-4 w-full" cargando={stock.isFetchingNextPage} onClick={() => stock.fetchNextPage()}>
          Cargar más
        </Boton>
      )}
    </>
  )
}

function Fila({ vehiculo: v, sucursal }: { vehiculo: Vehiculo; sucursal?: string }) {
  return (
    <Link to={`/panel/stock/${v.id}`} className="flex gap-3 border-t-4 border-tinta bg-white p-3 hover:bg-fondo">
      <div className="flex aspect-[4/3] w-28 shrink-0 items-center justify-center overflow-hidden bg-fondo sm:w-36">
        {v.portada_url ? (
          <FotoVehiculo url={v.portada_url} tamano="miniatura" alt="" loading="lazy" className="size-full object-cover" />
        ) : (
          <Bandera className="h-5 text-linea" />
        )}
      </div>
      <div className="min-w-0 flex-1">
        <p className="titulo line-clamp-2 text-sm">
          {v.marca} {v.modelo}
        </p>
        <p className="truncate text-sm text-apagado">{[v.version, v.anio, km(v.kilometraje)].filter(Boolean).join(' · ')}</p>
        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
          <p className="text-lg font-bold">{plata(v.precio, v.moneda_precio)}</p>
          <Estado estado={v.estado} />
        </div>
        <p className="truncate text-xs text-apagado">{[v.patente, sucursal].filter(Boolean).join(' · ')}</p>
      </div>
    </Link>
  )
}
