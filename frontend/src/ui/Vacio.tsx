import type { ReactNode } from 'react'

export function Vacio({ children }: { children: ReactNode }) {
  return <div className="border-2 border-dashed border-linea px-4 py-10 text-center text-apagado">{children}</div>
}
