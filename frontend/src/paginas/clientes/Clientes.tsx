import { useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useEquipo } from '../../api/agencia'
import { useClientes } from '../../api/clientes'
import type { Cliente } from '../../api/tipos'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { Boton } from '../../ui/Boton'
import { Cargando } from '../../ui/Cargando'
import { Titulo } from '../../ui/Titulo'
import { Vacio } from '../../ui/Vacio'
import { enlaceWhatsApp } from '../../ui/whatsapp'
import { dniLegible, nombreCompleto } from './datosCliente'

const ESPERA_BUSQUEDA_MS = 300

export function Clientes() {
  const [params, setParams] = useSearchParams()
  const buscar = params.get('buscar') ?? undefined
  const clientes = useClientes(buscar)
  const esDueno = useUsuario().data?.rol === 'dueno'
  const equipo = useEquipo(esDueno)
  const [texto, setTexto] = useState(buscar ?? '')
  const espera = useRef<ReturnType<typeof setTimeout>>(undefined)

  const lista = clientes.data?.pages.flat() ?? []
  // Al dueño le sirve ver de quién es cada uno, si hay más de una persona en el equipo.
  const nombres = equipo.data && equipo.data.length > 1 ? new Map(equipo.data.map((u) => [u.id, u.nombre])) : undefined

  return (
    <>
      <Titulo
        detalle={esDueno ? undefined : 'Los que cargaste vos.'}
        accion={
          <Link to="/panel/clientes/nuevo" className="titulo inline-flex min-h-11 items-center bg-tinta px-4 text-xs text-white hover:bg-black">
            + Cliente
          </Link>
        }
      >
        Clientes
      </Titulo>

      <input
        type="search"
        value={texto}
        onChange={(e) => {
          const nuevo = e.target.value
          setTexto(nuevo)
          clearTimeout(espera.current)
          espera.current = setTimeout(
            () =>
              setParams(nuevo.trim() ? { buscar: nuevo.trim() } : {}, {
                replace: true,
              }),
            ESPERA_BUSQUEDA_MS,
          )
        }}
        placeholder="Buscar: nombre, DNI o teléfono"
        aria-label="Buscar clientes"
        enterKeyHint="search"
        className="mb-4 block w-full border-2 border-tinta bg-white px-3 py-3 outline-none placeholder:text-apagado focus:border-black"
      />

      {clientes.isPending && <Cargando />}
      {clientes.isError && <Aviso>{clientes.error.message}</Aviso>}
      {clientes.isSuccess && lista.length === 0 && (
        <Vacio>{buscar ? 'No hay clientes que coincidan.' : 'Todavía no cargaste clientes.'}</Vacio>
      )}

      <ul className="space-y-2">
        {lista.map((c) => (
          <li key={c.id}>
            <Fila cliente={c} atiende={nombres?.get(c.usuario_id)} />
          </li>
        ))}
      </ul>

      {clientes.hasNextPage && (
        <Boton variante="secundario" className="mt-4 w-full" cargando={clientes.isFetchingNextPage} onClick={() => clientes.fetchNextPage()}>
          Cargar más
        </Boton>
      )}
    </>
  )
}

function Fila({ cliente: c, atiende }: { cliente: Cliente; atiende?: string }) {
  const whatsapp = enlaceWhatsApp(c.telefono)
  return (
    <div className="flex items-stretch border-t-4 border-tinta bg-white">
      <Link to={`/panel/clientes/${c.id}`} className="min-w-0 flex-1 p-3 hover:bg-fondo">
        <p className="titulo truncate text-sm">{nombreCompleto(c)}</p>
        <p className="truncate text-sm text-apagado">{c.telefono ?? 'Sin teléfono'}</p>
        {(c.dni || atiende) && (
          <p className="truncate text-xs text-apagado">
            {[c.dni && `DNI ${dniLegible(c.dni)}`, atiende && `Atiende ${atiende}`].filter(Boolean).join(' · ')}
          </p>
        )}
      </Link>
      {whatsapp && (
        // Desde la lista se le escribe sin entrar a la ficha: es lo que más se hace.
        <a
          href={whatsapp}
          target="_blank"
          rel="noreferrer"
          aria-label={`WhatsApp a ${nombreCompleto(c)}`}
          className="titulo flex shrink-0 items-center border-l border-linea px-4 text-[0.65rem] hover:bg-fondo"
        >
          WhatsApp
        </a>
      )}
    </div>
  )
}
