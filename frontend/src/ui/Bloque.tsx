import type { ReactNode } from 'react'

/** Un bloque de un formulario largo: subtítulo con filete fino, como en la ficha del PDF. */
export function Bloque({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <fieldset className="space-y-5">
      <legend className="titulo mb-4 w-full border-b border-tinta pb-1 text-xs">{titulo}</legend>
      {children}
    </fieldset>
  )
}
