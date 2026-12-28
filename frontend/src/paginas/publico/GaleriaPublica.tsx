import { useEffect, useRef, useState } from 'react'

type Props = { fotos: string[]; inicial: number; nombre: string; onCerrar: () => void }

/** Todas las fotos en pantalla completa: se deslizan con el dedo, con las flechas o con el teclado. */
export function GaleriaPublica({ fotos, inicial, nombre, onCerrar }: Props) {
  const dialogo = useRef<HTMLDialogElement>(null)
  const tira = useRef<HTMLDivElement>(null)
  const [actual, setActual] = useState(inicial)

  useEffect(() => {
    const d = dialogo.current!
    // showModal deja el foco adentro y cierra con Escape.
    if (d.showModal && !d.open) d.showModal()
    const t = tira.current!
    t.scrollLeft = inicial * t.clientWidth
    const antes = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = antes
    }
  }, [inicial])

  function ir(i: number) {
    const destino = Math.min(Math.max(i, 0), fotos.length - 1)
    const t = tira.current!
    setActual(destino)
    t.scrollTo?.({ left: destino * t.clientWidth, behavior: window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }

  return (
    <dialog
      ref={dialogo}
      aria-label={`Fotos: ${nombre}`}
      onClose={onCerrar}
      onKeyDown={(e) => {
        if (e.key === 'ArrowRight') ir(actual + 1)
        if (e.key === 'ArrowLeft') ir(actual - 1)
      }}
      className="m-0 h-dvh max-h-none w-screen max-w-none flex-col bg-black text-white open:flex"
    >
      <div className="flex items-center justify-between px-4 py-2">
        <p className="tabular-nums" aria-live="polite">
          {actual + 1} de {fotos.length}
        </p>
        <button type="button" onClick={onCerrar} className="titulo min-h-11 px-2 text-xs">
          Cerrar
        </button>
      </div>
      <div
        ref={tira}
        onScrollEnd={(e) => {
          const t = e.currentTarget
          if (t.clientWidth) setActual(Math.round(t.scrollLeft / t.clientWidth))
        }}
        className="flex min-h-0 flex-1 snap-x snap-mandatory overflow-x-auto [scrollbar-width:none]"
      >
        {fotos.map((url, i) => (
          <img key={url} src={url} alt={`${nombre}, foto ${i + 1}`} loading={i === inicial ? 'eager' : 'lazy'} className="h-full w-full shrink-0 snap-center object-contain" />
        ))}
      </div>
      <div className="flex justify-center gap-2 py-3">
        <button type="button" onClick={() => ir(actual - 1)} disabled={actual === 0} className="titulo min-h-11 px-4 text-xs disabled:opacity-40">
          ← Anterior
        </button>
        <button type="button" onClick={() => ir(actual + 1)} disabled={actual === fotos.length - 1} className="titulo min-h-11 px-4 text-xs disabled:opacity-40">
          Siguiente →
        </button>
      </div>
    </dialog>
  )
}
