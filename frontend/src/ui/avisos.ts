import { createContext, useContext } from 'react'

export type Avisar = (texto: string) => void

export const ContextoAvisos = createContext<Avisar>(() => {})

/** Muestra un momento un aviso corto ("Guardado"). Lo pone ProveedorDeAvisos. */
export function useAvisar(): Avisar {
  return useContext(ContextoAvisos)
}
