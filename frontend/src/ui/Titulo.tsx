import type { ReactNode } from 'react'

/**
 * Título de pantalla como el del PDF: mayúsculas espaciadas y un filete negro debajo.
 * `accion` va a la derecha, dentro del filete (por ejemplo, "+ Cargar").
 */
export function Titulo({ children, detalle, accion }: { children: ReactNode; detalle?: ReactNode; accion?: ReactNode }) {
  return (
    <div className="mb-6 flex items-end justify-between gap-4 border-b-4 border-tinta pb-3">
      <div className="min-w-0">
        <h1 className="titulo text-xl md:text-2xl">{children}</h1>
        {detalle && <p className="mt-1 text-sm text-apagado">{detalle}</p>}
      </div>
      {accion && <div className="shrink-0">{accion}</div>}
    </div>
  )
}
