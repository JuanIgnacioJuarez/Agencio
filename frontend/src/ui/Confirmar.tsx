import { useState, type ReactNode } from 'react'
import { Boton } from './Boton'

type Props = {
  /** Lo que dice el botón antes de confirmar: "Desactivar". */
  children: ReactNode
  pregunta: string
  onConfirmar: () => void
  cargando?: boolean
  className?: string
}

/**
 * Para lo que cuesta deshacer: el primer toque pregunta y recién el segundo hace. Sin
 * ventanas emergentes, que en el celular tapan lo que se está por cambiar.
 */
export function Confirmar({ children, pregunta, onConfirmar, cargando, className = '' }: Props) {
  const [preguntando, setPreguntando] = useState(false)
  if (!preguntando) {
    return (
      <Boton variante="secundario" className={className} onClick={() => setPreguntando(true)} cargando={cargando}>
        {children}
      </Boton>
    )
  }
  return (
    <div className={`border-l-4 border-tinta bg-white p-3 ${className}`}>
      <p className="mb-3 text-sm">{pregunta}</p>
      <div className="flex gap-2">
        <Boton
          onClick={() => {
            setPreguntando(false)
            onConfirmar()
          }}
        >
          Sí, {String(children).toLowerCase()}
        </Boton>
        <Boton variante="texto" onClick={() => setPreguntando(false)}>
          Cancelar
        </Boton>
      </div>
    </div>
  )
}
