/**
 * Achica una foto en el navegador antes de subirla. Una foto de celular pesa 4 a 12 MB y
 * en la playa se sube con datos móviles; el backend igual la baja a 1920 px. Se deja un
 * poco más grande (2400 px) para que el recorte final lo haga el servidor.
 *
 * `createImageBitmap` respeta la orientación de la cámara, y el JPEG que sale ya no trae
 * los metadatos (ubicación GPS incluida). Si el navegador no puede (o la foto ya es
 * chica), se sube la original: el backend la procesa igual.
 */
const LADO_MAXIMO = 2400
const CALIDAD = 0.85

export async function achicarFoto(archivo: File): Promise<Blob> {
  if (typeof createImageBitmap !== 'function' || !archivo.type.startsWith('image/')) return archivo
  try {
    const imagen = await createImageBitmap(archivo, { imageOrientation: 'from-image' })
    const escala = Math.min(1, LADO_MAXIMO / Math.max(imagen.width, imagen.height))
    if (escala === 1 && archivo.size < 2_000_000) {
      imagen.close()
      return archivo
    }
    const lienzo = document.createElement('canvas')
    lienzo.width = Math.round(imagen.width * escala)
    lienzo.height = Math.round(imagen.height * escala)
    lienzo.getContext('2d')?.drawImage(imagen, 0, 0, lienzo.width, lienzo.height)
    imagen.close()
    const achicada = await new Promise<Blob | null>((listo) => lienzo.toBlob(listo, 'image/jpeg', CALIDAD))
    return achicada && achicada.size < archivo.size ? achicada : archivo
  } catch {
    return archivo
  }
}
