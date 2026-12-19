import type { ReactNode } from 'react'
import { Encabezado } from '../ui/Encabezado'

/** Pantallas sin panel (login, cambiar contraseña, errores): la banda y una tarjeta. */
export function PantallaSimple({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-dvh">
      <div className="border-b-4 border-tinta">
        <Encabezado nombre="Agencio" />
      </div>
      <main className="mx-auto max-w-md px-5 py-10">{children}</main>
    </div>
  )
}
