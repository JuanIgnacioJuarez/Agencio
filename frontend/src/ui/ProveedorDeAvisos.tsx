import { useCallback, useRef, useState, type ReactNode } from 'react'
import { ContextoAvisos, type Avisar } from './avisos'

/** El aviso de "Guardado" que aparece un momento abajo, sobre la barra de secciones. */
export function ProveedorDeAvisos({ children }: { children: ReactNode }) {
  const [texto, setTexto] = useState<string | null>(null)
  const temporizador = useRef<ReturnType<typeof setTimeout>>(undefined)

  const avisar = useCallback<Avisar>((nuevo) => {
    clearTimeout(temporizador.current)
    setTexto(nuevo)
    temporizador.current = setTimeout(() => setTexto(null), 3000)
  }, [])

  return (
    <ContextoAvisos value={avisar}>
      {children}
      <div role="status" aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-20 z-20 flex justify-center px-4 md:bottom-6">
        {texto && <p className="titulo bg-tinta px-5 py-3 text-xs text-white shadow-lg">{texto}</p>}
      </div>
    </ContextoAvisos>
  )
}
