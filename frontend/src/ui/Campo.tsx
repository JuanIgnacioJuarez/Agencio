import { useId, type InputHTMLAttributes } from 'react'

type Props = InputHTMLAttributes<HTMLInputElement> & {
  etiqueta: string
  error?: string
  ayuda?: string
}

/** Un dato de un formulario: etiqueta arriba, línea abajo, como la ficha del PDF. */
export function Campo({ etiqueta, error, ayuda, className = '', ...resto }: Props) {
  const id = useId()
  const nota = error ?? ayuda
  return (
    <div className={className}>
      <label htmlFor={id} className="titulo block text-xs text-apagado">
        {etiqueta}
      </label>
      <input
        id={id}
        {...resto}
        aria-invalid={error ? true : undefined}
        aria-describedby={nota ? `${id}-nota` : undefined}
        className="mt-1 block w-full border-0 border-b-2 border-linea bg-transparent px-0 py-2 text-tinta outline-none transition-colors placeholder:text-linea focus:border-tinta aria-invalid:border-error"
      />
      {nota && (
        <p id={`${id}-nota`} className={`mt-1 text-sm ${error ? 'text-error' : 'text-apagado'}`}>
          {nota}
        </p>
      )}
    </div>
  )
}
