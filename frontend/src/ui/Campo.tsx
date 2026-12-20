import { useId, type ComponentProps, type ReactNode } from 'react'

type Comun = { etiqueta: string; error?: string; ayuda?: ReactNode }

const LINEA =
  'mt-1 block w-full border-0 border-b-2 border-linea bg-transparent px-0 py-2 text-tinta outline-none transition-colors placeholder:text-linea focus:border-tinta aria-invalid:border-error disabled:text-apagado'

/** Etiqueta, el control y una nota (ayuda o error) enganchados para los lectores de pantalla. */
function Envoltorio({
  etiqueta,
  error,
  ayuda,
  className,
  children,
}: Comun & { className?: string; children: (id: string, accesible: object) => ReactNode }) {
  const id = useId()
  const nota = error ?? ayuda
  const accesible = {
    'aria-invalid': error ? true : undefined,
    'aria-describedby': nota ? `${id}-nota` : undefined,
  }
  return (
    <div className={className}>
      <label htmlFor={id} className="titulo block text-xs text-apagado">
        {etiqueta}
      </label>
      {children(id, accesible)}
      {nota && (
        <p id={`${id}-nota`} className={`mt-1 text-sm ${error ? 'text-error' : 'text-apagado'}`}>
          {nota}
        </p>
      )}
    </div>
  )
}

/**
 * Un dato de un formulario: etiqueta arriba, línea abajo, como la ficha del PDF. Acepta
 * `ref`, así que se usa directo con `register` de react-hook-form.
 */
export function Campo({ etiqueta, error, ayuda, className, ...resto }: ComponentProps<'input'> & Comun) {
  return (
    <Envoltorio etiqueta={etiqueta} error={error} ayuda={ayuda} className={className}>
      {(id, accesible) => <input id={id} {...resto} {...accesible} className={LINEA} />}
    </Envoltorio>
  )
}

export function Selector({
  etiqueta,
  error,
  ayuda,
  className,
  children,
  ...resto
}: ComponentProps<'select'> & Comun) {
  return (
    <Envoltorio etiqueta={etiqueta} error={error} ayuda={ayuda} className={className}>
      {(id, accesible) => (
        <div className="relative">
          <select id={id} {...resto} {...accesible} className={`${LINEA} appearance-none pr-6`}>
            {children}
          </select>
          <span aria-hidden="true" className="pointer-events-none absolute right-0 bottom-2.5 text-xs">
            ▼
          </span>
        </div>
      )}
    </Envoltorio>
  )
}
