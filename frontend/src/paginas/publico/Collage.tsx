import type { ReactNode } from 'react'
import { Bandera } from '../../ui/Bandera'
import { FotoVehiculo } from '../../ui/FotoVehiculo'

type Props = {
  fotos: string[]
  /** Qué se ve, para quien no ve la foto principal. */
  alt: string
  /** Lo que va encima de la foto principal: nombre, precio. */
  children?: ReactNode
  /** Si está, cada foto se toca y abre la galería en esa. */
  onAbrir?: (indice: number) => void
}

const CHICAS = 4

/**
 * Una foto grande y hasta cuatro chicas: al costado en escritorio, en una tira abajo en
 * el celular. Con pocas fotos se acomoda sin huecos, y el alto total es siempre el mismo:
 * al pasar de un vehículo a otro, lo de abajo no salta.
 */
export function Collage({ fotos, alt, children, onAbrir }: Props) {
  const chicas = fotos.slice(1, 1 + CHICAS)
  const restantes = fotos.length - 1 - chicas.length
  const cuadricula = chicas.length === 4 ? 'md:grid-cols-2 md:grid-rows-2' : 'md:auto-rows-fr md:grid-cols-1'
  const anchoPrincipal = chicas.length === 0 ? 'md:w-full' : chicas.length === 4 ? 'md:w-[62.5%]' : 'md:w-[72%]'

  return (
    <div className="flex aspect-square flex-col gap-1 md:aspect-[5/2] md:flex-row">
      <div className={`relative min-h-0 w-full flex-1 overflow-hidden bg-linea md:h-full md:flex-none ${anchoPrincipal}`}>
        {fotos.length > 0 ? (
          <Foto url={fotos[0]} alt={alt} principal onAbrir={onAbrir && (() => onAbrir(0))} etiqueta="Ver las fotos en grande" />
        ) : (
          <div className="flex size-full items-center justify-center text-apagado">
            <Bandera className="h-10" />
          </div>
        )}
        {children}
      </div>
      {chicas.length > 0 && (
        <div className={`grid h-1/4 auto-cols-fr grid-flow-col gap-1 md:h-full md:min-w-0 md:flex-1 md:grid-flow-row ${cuadricula}`}>
          {chicas.map((url, i) => (
            <div key={url} className="relative min-h-0 overflow-hidden bg-linea">
              <Foto url={url} alt="" onAbrir={onAbrir && (() => onAbrir(i + 1))} etiqueta={`Ver la foto ${i + 2}`} />
              {onAbrir && restantes > 0 && i === chicas.length - 1 && (
                <span className="pointer-events-none absolute inset-0 flex items-center justify-center bg-black/55 text-lg font-bold text-white">+{restantes}</span>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function Foto({ url, alt, principal = false, onAbrir, etiqueta }: { url: string; alt: string; principal?: boolean; onAbrir?: () => void; etiqueta: string }) {
  const img = <FotoVehiculo url={url} tamano={principal ? 'principal' : 'chica'} alt={alt} loading={principal ? 'eager' : 'lazy'} fetchPriority={principal ? 'high' : 'auto'} className="absolute inset-0 size-full object-cover" />
  if (!onAbrir) return img
  return (
    <button type="button" aria-label={etiqueta} onClick={onAbrir} className="absolute inset-0 cursor-zoom-in focus-visible:z-10 focus-visible:outline-4 focus-visible:-outline-offset-4 focus-visible:outline-white">
      {img}
    </button>
  )
}
