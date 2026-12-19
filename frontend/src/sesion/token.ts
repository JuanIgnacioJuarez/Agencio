/**
 * El token de sesión que devuelve /auth/login.
 *
 * Va en localStorage para que la sesión sobreviva a cerrar la pestaña (los vendedores
 * entran y salen de la app en el celular todo el día). La contra: un script inyectado
 * en la página (XSS) lo podría leer. React escapa todo lo que muestra y no usamos
 * HTML crudo; el token vence en 12 horas. Ver decisiones, paso 8.
 *
 * Se lee con useSyncExternalStore: cuando cambia (login, logout, un 401), todos los
 * componentes que lo usan se enteran.
 */
const CLAVE = 'agencio.token'
const oyentes = new Set<() => void>()

export function leerToken(): string | null {
  return localStorage.getItem(CLAVE)
}

export function guardarToken(token: string | null): void {
  if (token) localStorage.setItem(CLAVE, token)
  else localStorage.removeItem(CLAVE)
  oyentes.forEach((avisar) => avisar())
}

export function suscribirToken(avisar: () => void): () => void {
  oyentes.add(avisar)
  // Otra pestaña cerró la sesión o entró con otro usuario.
  const deOtraPestana = (evento: StorageEvent) => {
    if (evento.key === CLAVE) avisar()
  }
  window.addEventListener('storage', deOtraPestana)
  return () => {
    oyentes.delete(avisar)
    window.removeEventListener('storage', deOtraPestana)
  }
}
