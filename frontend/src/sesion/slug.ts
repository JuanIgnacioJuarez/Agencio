/** "Autos Maipú S.A." → "autos-maipu-s-a": la dirección del catálogo de la agencia. */
export function aSlug(texto: string): string {
  return texto
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60)
    .replace(/-+$/, '')
}

export const PATRON_SLUG = /^[a-z0-9]+(-[a-z0-9]+)*$/
