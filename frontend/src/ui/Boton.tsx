import type { ButtonHTMLAttributes } from 'react'

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  variante?: 'primario' | 'secundario' | 'texto'
  cargando?: boolean
}

const VARIANTES = {
  primario: 'bg-tinta text-white hover:bg-black disabled:bg-apagado',
  secundario: 'border-2 border-tinta bg-white text-tinta hover:bg-fondo disabled:text-apagado',
  texto: 'text-tinta underline-offset-4 hover:underline disabled:text-apagado',
}

export function Boton({ variante = 'primario', cargando = false, className = '', children, disabled, ...resto }: Props) {
  return (
    <button
      type="button"
      {...resto}
      disabled={disabled || cargando}
      aria-busy={cargando || undefined}
      className={`titulo inline-flex min-h-12 items-center justify-center gap-2 px-5 text-sm transition-colors disabled:cursor-not-allowed ${VARIANTES[variante]} ${className}`}
    >
      {cargando ? 'Un momento…' : children}
    </button>
  )
}
