/**
 * Qué archivo baja el navegador para cada foto. La API guarda el original y dos versiones
 * más angostas al lado ("abc.webp" → "abc-480.webp"; `ANCHOS_CHICOS` en backend/app/imagenes.py).
 */
const ANCHOS = [480, 960]
const ANCHO_ORIGINAL = 1920

export type Tamano = keyof typeof TAMANOS

/**
 * `sizes`: cuánto ocupa la foto en la pantalla, para que el navegador elija. En el celular
 * se declara menos de lo real a propósito: con pantallas 3x pediría la de 1920, y la de
 * 960 se ve igual.
 */
export const TAMANOS = {
  miniatura: { sizes: '160px', original: false },
  tarjeta: { sizes: '(min-width: 640px) 400px, 320px', original: false },
  principal: { sizes: '(min-width: 768px) 63vw, 320px', original: true },
  chica: { sizes: '(min-width: 768px) 25vw, 100px', original: false },
}

export function fuentes(url: string, tamano: Tamano): { src: string; srcSet?: string; sizes?: string } {
  if (!url.endsWith('.webp')) return { src: url }
  const base = url.slice(0, -'.webp'.length)
  const { sizes, original } = TAMANOS[tamano]
  const srcSet = ANCHOS.map((a) => `${base}-${a}.webp ${a}w`)
  if (original) srcSet.push(`${url} ${ANCHO_ORIGINAL}w`)
  return { src: url, srcSet: srcSet.join(', '), sizes }
}

/** Baja una foto antes de mostrarla: la misma que va a elegir la pantalla, no otra. */
export function precargar(url: string, tamano: Tamano) {
  const { src, srcSet, sizes } = fuentes(url, tamano)
  const img = new Image()
  if (sizes) img.sizes = sizes
  if (srcSet) img.srcset = srcSet
  img.src = src
}
