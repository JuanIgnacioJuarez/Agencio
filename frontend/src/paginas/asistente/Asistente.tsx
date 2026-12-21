import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { useCharla, useCharlaNueva, useEnviar, type MensajeCharla } from '../../api/asistente'
import { useUsuario } from '../../sesion/sesion'
import { Boton } from '../../ui/Boton'
import { Titulo } from '../../ui/Titulo'
import { enlaceDeAccion, MAX_MENSAJE, sugerencias } from './datosAsistente'

/**
 * Chat pensado para el celular: los mensajes de arriba abajo y el campo pegado abajo,
 * sobre la barra de secciones. La charla sigue si se va a ver lo que armó y se vuelve.
 */
export function Asistente() {
  const charla = useCharla()
  const enviar = useEnviar()
  const nueva = useCharlaNueva()
  const rol = useUsuario().data?.rol
  const [texto, setTexto] = useState('')
  const final = useRef<HTMLDivElement>(null)
  const mensajes = charla.data.mensajes

  useEffect(() => {
    final.current?.scrollIntoView?.({ block: 'end' })
  }, [mensajes.length, enviar.isPending])

  function mandar(mensaje: string) {
    const limpio = mensaje.trim()
    if (!limpio || enviar.isPending) return
    setTexto('')
    enviar.mutate(limpio, {
      // Si falló, el texto vuelve al campo para reintentar sin escribirlo de nuevo.
      onError: () => setTexto(limpio),
    })
  }

  return (
    <div className="flex min-h-[calc(100dvh-12rem)] flex-col md:min-h-[calc(100dvh-8rem)]">
      <Titulo
        detalle="Busca en el stock, en los clientes y en los textos de la agencia, y arma presupuestos."
        accion={
          mensajes.length > 0 && (
            <Boton variante="secundario" onClick={nueva} disabled={enviar.isPending}>
              Charla nueva
            </Boton>
          )
        }
      >
        Asistente
      </Titulo>

      <div className="flex-1 space-y-4" aria-live="polite">
        {mensajes.length === 0 && (
          <div className="space-y-2">
            <p className="text-sm text-apagado">Probá con:</p>
            <ul className="flex flex-wrap gap-2">
              {sugerencias(rol).map((s) => (
                <li key={s}>
                  <button type="button" onClick={() => mandar(s)} className="min-h-11 border-2 border-tinta bg-white px-3 text-left text-sm hover:bg-fondo">
                    {s}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
        {mensajes.map((m, i) => (
          <Burbuja key={i} mensaje={m} />
        ))}
        {enviar.isPending && <p className="text-sm text-apagado italic">Pensando…</p>}
        <div ref={final} />
      </div>

      <form
        className="sticky bottom-14 -mx-4 mt-6 flex items-end gap-2 border-t-2 border-tinta bg-fondo px-4 py-3 md:bottom-0 md:mx-0 md:px-0"
        onSubmit={(e) => {
          e.preventDefault()
          mandar(texto)
        }}
      >
        <label htmlFor="mensaje" className="sr-only">
          Mensaje
        </label>
        <textarea
          id="mensaje"
          rows={1}
          maxLength={MAX_MENSAJE}
          value={texto}
          placeholder="Escribí tu consulta"
          onChange={(e) => setTexto(e.target.value)}
          onKeyDown={(e) => {
            // Enter manda; Shift+Enter, otro renglón.
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              mandar(texto)
            }
          }}
          className="max-h-40 min-h-12 flex-1 resize-none border-2 border-tinta bg-white px-3 py-2.5 [field-sizing:content] focus:outline-none"
        />
        <Boton type="submit" disabled={!texto.trim()} cargando={enviar.isPending}>
          Enviar
        </Boton>
      </form>
    </div>
  )
}

function Burbuja({ mensaje: m }: { mensaje: MensajeCharla }) {
  if (m.rol === 'usuario') {
    return <p className="ml-auto w-fit max-w-[85%] bg-tinta px-3 py-2 whitespace-pre-line text-white">{m.texto}</p>
  }
  if (m.rol === 'error') {
    return (
      <p role="alert" className="max-w-[85%] border-l-4 border-error bg-white px-3 py-2 text-sm text-error">
        {m.texto}
      </p>
    )
  }
  const enlaces = m.acciones.map(enlaceDeAccion).filter((e) => e !== null)
  return (
    <div className="max-w-[85%] border-l-4 border-tinta bg-white px-3 py-2">
      <p className="whitespace-pre-line">{m.texto}</p>
      {enlaces.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-3">
          {enlaces.map((e) => (
            <Link key={e.ruta} to={e.ruta} className="titulo text-xs underline underline-offset-4">
              {e.texto} →
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
