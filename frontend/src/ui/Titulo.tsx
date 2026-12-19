import type { ReactNode } from 'react'

/** Título de pantalla como el del PDF: mayúsculas espaciadas y un filete negro debajo. */
export function Titulo({ children, detalle }: { children: ReactNode; detalle?: ReactNode }) {
  return (
    <div className="mb-6 border-b-4 border-tinta pb-3">
      <h1 className="titulo text-xl md:text-2xl">{children}</h1>
      {detalle && <p className="mt-1 text-sm text-apagado">{detalle}</p>}
    </div>
  )
}
