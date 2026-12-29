import type { ComponentProps } from 'react'
import { fuentes, type Tamano } from './fotos'

/** Una foto de un vehículo, en el tamaño justo. Si falta la versión chica, usa la original. */
export function FotoVehiculo({ url, tamano, ...resto }: Omit<ComponentProps<'img'>, 'src' | 'srcSet' | 'sizes'> & { url: string; tamano: Tamano; alt: string }) {
  const { src, srcSet, sizes } = fuentes(url, tamano)
  // `sizes` y `srcSet` antes que `src`: al revés, el navegador empieza a bajar la grande.
  return <img key={url} {...resto} sizes={sizes} srcSet={srcSet} src={src} onError={(e) => e.currentTarget.removeAttribute('srcset')} />
}
