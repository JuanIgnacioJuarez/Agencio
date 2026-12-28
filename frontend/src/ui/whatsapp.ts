/**
 * El link de WhatsApp para un teléfono como lo anota una agencia argentina:
 * "261 15-555-0000", "0261 4555000", "+54 9 11 5555-5555".
 *
 * WhatsApp pide el número internacional sin signos: 54, 9 (celular), código de área sin
 * el 0 y número sin el 15. Si no se puede armar con seguridad, devuelve null y la
 * pantalla muestra el teléfono sin link: mejor eso que abrir un chat con otra persona.
 */
export function enlaceWhatsApp(telefono: string | null | undefined, mensaje?: string): string | null {
  const numero = numeroWhatsApp(telefono)
  if (!numero) return null
  return `https://wa.me/${numero}${mensaje ? `?text=${encodeURIComponent(mensaje)}` : ''}`
}

export function numeroWhatsApp(telefono: string | null | undefined): string | null {
  if (!telefono) return null
  const crudo = telefono.trim()
  let digitos = crudo.replace(/\D/g, '')
  const internacional = crudo.startsWith('+') || digitos.startsWith('00')
  digitos = digitos.replace(/^00/, '')

  if (internacional || (digitos.startsWith('54') && digitos.length >= 12)) {
    if (!digitos.startsWith('54')) return digitos.length >= 8 && digitos.length <= 15 ? digitos : null
    digitos = digitos.slice(2).replace(/^9/, '')
  }
  digitos = digitos.replace(/^0/, '')
  if (digitos.length === 12) digitos = sinQuince(digitos) ?? digitos
  return digitos.length === 10 ? `549${digitos}` : null
}

/** El 15 va después del código de área, que tiene de 2 a 4 dígitos (11, 261, 2954). */
function sinQuince(digitos: string): string | null {
  for (const desde of [2, 3, 4]) {
    if (digitos.slice(desde, desde + 2) === '15') return digitos.slice(0, desde) + digitos.slice(desde + 2)
  }
  return null
}
