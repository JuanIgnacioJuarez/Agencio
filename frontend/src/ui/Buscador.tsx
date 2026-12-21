import { useRef, useState } from 'react'

const ESPERA_MS = 300

/** Un campo de búsqueda que avisa cuando se deja de escribir, no en cada letra. */
export function Buscador({ etiqueta, placeholder, onBuscar }: { etiqueta: string; placeholder: string; onBuscar: (texto: string) => void }) {
  const [texto, setTexto] = useState('')
  const espera = useRef<ReturnType<typeof setTimeout>>(undefined)
  return (
    <input
      type="search"
      value={texto}
      onChange={(e) => {
        const nuevo = e.target.value
        setTexto(nuevo)
        clearTimeout(espera.current)
        espera.current = setTimeout(() => onBuscar(nuevo.trim()), ESPERA_MS)
      }}
      placeholder={placeholder}
      aria-label={etiqueta}
      enterKeyHint="search"
      className="block w-full border-2 border-tinta bg-white px-3 py-3 outline-none placeholder:text-apagado focus:border-black"
    />
  )
}
