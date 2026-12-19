import type { ReactNode } from 'react'

export function Aviso({ tipo = 'error', children }: { tipo?: 'error' | 'info'; children: ReactNode }) {
  const estilo = tipo === 'error' ? 'border-error bg-error-fondo text-error' : 'border-tinta bg-white text-tinta'
  return (
    <div role={tipo === 'error' ? 'alert' : 'status'} className={`border-l-4 px-4 py-3 text-sm ${estilo}`}>
      {children}
    </div>
  )
}
