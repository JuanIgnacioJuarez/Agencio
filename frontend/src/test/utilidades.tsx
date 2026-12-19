import { render } from '@testing-library/react'
import { createMemoryRouter } from 'react-router'
import { vi } from 'vitest'
import { API_URL } from '../api/cliente'
import { App } from '../app/App'
import { rutas } from '../app/rutas'

type Respuesta = { status?: number; cuerpo?: unknown; headers?: Record<string, string> }
type Manejador = Respuesta | ((pedido: Request) => Respuesta)

/**
 * API falsa: "GET /auth/yo" → respuesta. Lo que no está en el mapa falla el test, así
 * nunca se llama de verdad a un servidor.
 */
export function apiFalsa(mapa: Record<string, Manejador>) {
  const pedidos: Request[] = []
  const espia = vi.fn(async (entrada: RequestInfo | URL, init?: RequestInit) => {
    const pedido = new Request(entrada, init)
    pedidos.push(pedido)
    const ruta = pedido.url.replace(API_URL, '').split('?')[0]
    const manejador = mapa[`${pedido.method} ${ruta}`]
    if (!manejador) throw new Error(`Pedido inesperado: ${pedido.method} ${ruta}`)
    const { status = 200, cuerpo, headers = {} } =
      typeof manejador === 'function' ? manejador(pedido) : manejador
    const conCuerpo = cuerpo !== undefined && status !== 204
    return new Response(conCuerpo ? JSON.stringify(cuerpo) : null, {
      status,
      headers: conCuerpo ? { 'Content-Type': 'application/json', ...headers } : headers,
    })
  })
  vi.stubGlobal('fetch', espia)
  return { pedidos, espia }
}

export function mostrar(ruta: string) {
  const router = createMemoryRouter(rutas, { initialEntries: [ruta] })
  render(<App router={router} />)
  return router
}

export const DUENO = {
  id: 'u1',
  agencia_id: 'a1',
  sucursal_id: 's1',
  nombre: 'Nacho',
  email: 'nacho@autos-maipu.com',
  rol: 'dueno',
  activo: true,
  debe_cambiar_password: false,
}

export const AGENCIA = {
  nombre: 'Autos Maipú',
  slug: 'autos-maipu',
  email: 'hola@autos-maipu.com',
  telefono: null,
  whatsapp: null,
  logo_url: null,
}
