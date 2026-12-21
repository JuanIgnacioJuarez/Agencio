import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useAvisos, useMarcarLeida, useMarcarTodas, useResumenAvisos } from '../../api/notificaciones'
import type { Notificacion } from '../../api/tipos'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Boton } from '../../ui/Boton'
import { Cargando } from '../../ui/Cargando'
import { fecha } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'
import { Vacio } from '../../ui/Vacio'
import { destinoDeAviso, NOMBRE_AVISO } from './datosNotificaciones'

export function Notificaciones() {
  const [soloNoLeidas, setSoloNoLeidas] = useState(false)
  const avisos = useAvisos(soloNoLeidas)
  const resumen = useResumenAvisos()
  const todas = useMarcarTodas()
  const avisar = useAvisar()
  const lista = avisos.data?.pages.flat() ?? []
  const noLeidas = resumen.data?.no_leidas ?? 0

  return (
    <>
      <Titulo detalle={noLeidas > 0 ? (noLeidas === 1 ? '1 sin leer.' : `${noLeidas} sin leer.`) : 'Estás al día.'}>Notificaciones</Titulo>

      {/* El botón va con los filtros y no en el título: en el celular no entran los dos. */}
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div role="group" aria-label="Mostrar" className="flex gap-2">
          {[
            { valor: false, texto: 'Todas' },
            { valor: true, texto: 'Sin leer' },
          ].map((o) => (
            <button
              key={o.texto}
              type="button"
              aria-pressed={soloNoLeidas === o.valor}
              onClick={() => setSoloNoLeidas(o.valor)}
              className={`titulo min-h-9 border-2 border-tinta px-3 text-[0.65rem] ${soloNoLeidas === o.valor ? 'bg-tinta text-white' : 'bg-white text-tinta'}`}
            >
              {o.texto}
            </button>
          ))}
        </div>
        {noLeidas > 0 && (
          <Boton
            variante="texto"
            className="ml-auto min-h-9 px-0 text-xs"
            cargando={todas.isPending}
            onClick={() => todas.mutate(undefined, { onSuccess: () => avisar('Todas leídas') })}
          >
            Marcar todas leídas
          </Boton>
        )}
      </div>

      {todas.isError && <Aviso>{todas.error.message}</Aviso>}
      {avisos.isPending && <Cargando />}
      {avisos.isError && <Aviso>{avisos.error.message}</Aviso>}
      {avisos.isSuccess && lista.length === 0 && <Vacio>{soloNoLeidas ? 'No tenés avisos sin leer.' : 'Todavía no tenés avisos.'}</Vacio>}
      <ul className="space-y-2">
        {lista.map((n) => (
          <li key={n.id}>
            <FilaAviso aviso={n} />
          </li>
        ))}
      </ul>
      {avisos.hasNextPage && (
        <Boton variante="secundario" className="mt-4 w-full" cargando={avisos.isFetchingNextPage} onClick={() => avisos.fetchNextPage()}>
          Cargar más
        </Boton>
      )}
    </>
  )
}

/** Tocar el aviso lo marca leído y lleva a donde se resuelve. También va en el inicio. */
export function FilaAviso({ aviso: n }: { aviso: Notificacion }) {
  const leer = useMarcarLeida()
  const navegar = useNavigate()
  const destino = destinoDeAviso(n)

  return (
    <div className={`flex items-start gap-3 border-l-4 bg-white p-3 ${n.leida ? 'border-linea' : 'border-tinta'}`}>
      <button
        type="button"
        disabled={!destino && n.leida}
        onClick={() => {
          if (!n.leida) leer.mutate(n.id)
          if (destino) navegar(destino)
        }}
        className="min-w-0 flex-1 text-left disabled:cursor-default"
      >
        <span className="titulo block text-[0.6rem] text-apagado">
          {NOMBRE_AVISO[n.tipo]} · {fecha(n.creado_en)}
        </span>
        <span className={`block ${n.leida ? 'text-apagado' : 'font-bold'}`}>{n.mensaje}</span>
      </button>
      {!n.leida && (
        <Boton variante="texto" className="min-h-0 shrink-0 px-0 text-xs" cargando={leer.isPending} onClick={() => leer.mutate(n.id)}>
          Leída
        </Boton>
      )}
    </div>
  )
}
