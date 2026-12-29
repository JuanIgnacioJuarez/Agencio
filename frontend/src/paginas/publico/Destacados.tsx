import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router'
import { useVehiculoPublico } from '../../api/publico'
import type { VehiculoEnCatalogo, VehiculoPublico } from '../../api/tipos'
import { plata } from '../../ui/formato'
import { precargar } from '../../ui/fotos'
import { Collage } from './Collage'
import { nombreVehiculo, resumen } from './datosPublico'

export const CADA_MS = 6000
const CONTROL = 'flex size-11 items-center justify-center bg-tinta/80 text-white hover:bg-tinta'

/**
 * El collage de arriba: los últimos vehículos con foto, de a uno. Pasa solo, salvo que
 * se lo esté mirando (mouse o foco encima), que se lo pause o que el sistema pida menos
 * movimiento.
 */
export function Destacados({ slug, vehiculos }: { slug: string; vehiculos: VehiculoEnCatalogo[] }) {
  const [{ indice, previo }, setLugar] = useState<{ indice: number; previo: number | null }>({ indice: 0, previo: null })
  const [pausado, setPausado] = useState(() => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false)
  const [encima, setEncima] = useState(false)
  const varios = vehiculos.length > 1
  const actual = vehiculos[indice % vehiculos.length]
  const siguiente = vehiculos[(indice + 1) % vehiculos.length]
  const anterior = previo === null ? undefined : vehiculos[previo % vehiculos.length]
  const detalle = useVehiculoPublico(slug, actual.id)
  const detalleAnterior = useVehiculoPublico(slug, anterior?.id ?? '', Boolean(anterior))
  // El que viene se pide antes, así el cambio no muestra un collage a medio cargar.
  useVehiculoPublico(slug, siguiente.id, varios)
  const urlSiguiente = siguiente.portada_url
  const cantidad = vehiculos.length
  const mover = useCallback(
    (paso: number) => setLugar(({ indice: i }) => ({ indice: (i + paso + cantidad) % cantidad, previo: i })),
    [cantidad],
  )

  useEffect(() => {
    if (varios && urlSiguiente) precargar(urlSiguiente, 'principal')
  }, [varios, urlSiguiente])

  useEffect(() => {
    if (!varios || pausado || encima) return
    const reloj = setInterval(() => {
      if (!document.hidden) mover(1)
    }, CADA_MS)
    return () => clearInterval(reloj)
    // Con `indice`, tocar una flecha reinicia la cuenta: no cambia enseguida otra vez.
  }, [varios, pausado, encima, indice, mover])

  return (
    <section
      aria-label="Últimos ingresos"
      className="relative mb-8 md:mb-12"
      // Solo el mouse y el teclado: en el celular, tocar una flecha lo dejaría frenado.
      onPointerEnter={(e) => e.pointerType === 'mouse' && setEncima(true)}
      onPointerLeave={() => setEncima(false)}
      onFocus={(e) => e.target.matches(':focus-visible') && setEncima(true)}
      onBlur={() => setEncima(false)}
    >
      {/* El anterior queda debajo mientras aparece el nuevo: se funden, sin un parpadeo. */}
      {anterior && (
        <div aria-hidden="true" className="absolute inset-0">
          <Collage fotos={fotosDe(anterior, detalleAnterior.data)} alt="" />
        </div>
      )}
      <Link key={actual.id} to={`/${slug}/${actual.id}`} className="relative block animate-aparecer motion-reduce:animate-none">
        <Collage fotos={fotosDe(actual, detalle.data)} alt="">
          <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/80 to-transparent px-4 pt-16 pb-4 text-white md:px-6 md:pb-6">
            <p className="titulo text-lg md:text-2xl">{nombreVehiculo(actual)}</p>
            <p className="text-sm md:text-base">{resumen(actual)}</p>
            <p className="mt-1 text-xl font-bold md:text-2xl">{plata(actual.precio, actual.moneda_precio)}</p>
          </div>
        </Collage>
      </Link>
      <p className="titulo pointer-events-none absolute top-3 left-3 bg-white px-2 py-1 text-[0.6rem]">Recién ingresado</p>
      {varios && (
        <div className="absolute top-0 right-0 flex gap-px">
          <button type="button" aria-label="Anterior" onClick={() => mover(-1)} className={CONTROL}>
            <Icono d="M15 5l-7 7 7 7" />
          </button>
          <button type="button" aria-label={pausado ? 'Reanudar' : 'Pausar'} onClick={() => setPausado(!pausado)} className={CONTROL}>
            <Icono d={pausado ? 'M8 5l11 7-11 7z' : 'M9 5v14M15 5v14'} />
          </button>
          <button type="button" aria-label="Siguiente" onClick={() => mover(1)} className={CONTROL}>
            <Icono d="M9 5l7 7-7 7" />
          </button>
        </div>
      )}
    </section>
  )
}

/** Hasta que llega el detalle, solo la portada. */
function fotosDe(v: VehiculoEnCatalogo, detalle: VehiculoPublico | undefined): string[] {
  return detalle?.fotos.length ? detalle.fotos : [v.portada_url!]
}

function Icono({ d }: { d: string }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="size-5" fill="none" stroke="currentColor" strokeWidth="2.5">
      <path d={d} />
    </svg>
  )
}
