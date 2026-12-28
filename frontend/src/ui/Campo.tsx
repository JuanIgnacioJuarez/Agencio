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

export function AreaDeTexto({ etiqueta, error, ayuda, className, ...resto }: ComponentProps<'textarea'> & Comun) {
  return (
    <Envoltorio etiqueta={etiqueta} error={error} ayuda={ayuda} className={className}>
      {(id, accesible) => <textarea id={id} rows={5} {...resto} {...accesible} className={`${LINEA} resize-y`} />}
    </Envoltorio>
  )
}

/** Una casilla de sí o no, con la etiqueta al lado y un área grande para el dedo. */
export function Casilla({ etiqueta, ayuda, className = '', ...resto }: ComponentProps<'input'> & { etiqueta: string; ayuda?: string }) {
  const id = useId()
  return (
    <div className={`flex min-h-12 items-start gap-3 ${className}`}>
      <input id={id} type="checkbox" aria-describedby={ayuda ? `${id}-nota` : undefined} {...resto} className="mt-0.5 size-5 shrink-0 cursor-pointer accent-tinta" />
      <div>
        <label htmlFor={id} className="block cursor-pointer">
          {etiqueta}
        </label>
        {ayuda && (
          <p id={`${id}-nota`} className="text-sm text-apagado">
            {ayuda}
          </p>
        )}
      </div>
    </div>
  )
}

/**
 * Elegir una entre pocas opciones a la vista (auto o moto, ARS o USD): un toque, sin
 * abrir una lista. Son radios, así que se usa con `register` igual que un input.
 */
export function Opciones({
  etiqueta,
  opciones,
  error,
  elegida,
  ...resto
}: Omit<ComponentProps<'input'>, 'type' | 'value'> & {
  etiqueta: string
  opciones: { valor: string; texto: string }[]
  error?: string
  /** La opción marcada, si se maneja con estado y no con `register`. */
  elegida?: string
}) {
  return (
    <fieldset>
      <legend className="titulo mb-2 block text-xs text-apagado">{etiqueta}</legend>
      <div className="flex">
        {opciones.map((o) => (
          <label key={o.valor} className="-ml-0.5 flex-1 cursor-pointer first:ml-0">
            <input type="radio" value={o.valor} {...resto} {...(elegida === undefined ? {} : { checked: o.valor === elegida })} className="peer sr-only" />
            <span className="titulo flex min-h-11 items-center justify-center border-2 border-tinta text-xs text-tinta peer-checked:bg-tinta peer-checked:text-white peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2">
              {o.texto}
            </span>
          </label>
        ))}
      </div>
      {error && <p className="mt-1 text-sm text-error">{error}</p>}
    </fieldset>
  )
}
