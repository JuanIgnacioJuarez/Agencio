import { render } from '@testing-library/react'
import { createMemoryRouter } from 'react-router'
import { vi } from 'vitest'
import { API_URL } from '../api/cliente'
import { App } from '../app/App'
import { rutas } from '../app/rutas'
// El panel se baja al entrar; en los tests ya está, así ninguno depende de cuánto tarda.
import '../app/paginasPanel'
import { guardarToken } from '../sesion/token'

type Respuesta = { status?: number; cuerpo?: unknown; headers?: Record<string, string> }
/** El pedido, y si mandó archivos, el FormData tal cual (Request no acepta el de jsdom). */
export type Pedido = Request & { formulario?: FormData }
/**
 * Un Response se devuelve tal cual: para lo que no es JSON, como un PDF. Una promesa
 * deja la respuesta en espera, para ver lo que muestra la pantalla mientras tanto.
 */
type Manejador = Respuesta | ((pedido: Pedido) => Respuesta | Response | Promise<Respuesta>)

/**
 * API falsa: "GET /auth/yo" → respuesta. Lo que no está en el mapa falla el test, así
 * nunca se llama de verdad a un servidor.
 */
export function apiFalsa(mapa: Record<string, Manejador>) {
  const pedidos: Pedido[] = []
  const espia = vi.fn(async (entrada: RequestInfo | URL, init?: RequestInit) => {
    const formulario = init?.body instanceof FormData ? init.body : undefined
    const pedido: Pedido = Object.assign(new Request(entrada, formulario ? { ...init, body: undefined } : init), { formulario })
    pedidos.push(pedido)
    const ruta = pedido.url.replace(API_URL, '').split('?')[0]
    const manejador = mapa[`${pedido.method} ${ruta}`]
    if (!manejador) throw new Error(`Pedido inesperado: ${pedido.method} ${ruta}`)
    const resultado = typeof manejador === 'function' ? await manejador(pedido) : manejador
    if (resultado instanceof Response) return resultado
    const { status = 200, cuerpo, headers = {} } = resultado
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

export const VENDEDOR = {
  ...DUENO,
  id: 'u2',
  nombre: 'Lucía',
  email: 'lucia@autos-maipu.com',
  rol: 'vendedor',
}

export const SUCURSALES = [
  { id: 's1', nombre: 'Casa central', direccion: 'San Martín 1234', telefono: null, whatsapp: '2615550000' },
  { id: 's2', nombre: 'Godoy Cruz', direccion: 'Perú 50', telefono: '2614440000', whatsapp: null },
]

/** Un usuario con sesión en el panel: GET /auth/yo y /agencia ya respondidos. */
export function conSesion(usuario: object = DUENO) {
  guardarToken('tok')
  // El contador de avisos de la banda se pide en todas las pantallas del panel.
  return { 'GET /auth/yo': { cuerpo: usuario }, 'GET /agencia': { cuerpo: AGENCIA }, 'GET /notificaciones/resumen': { cuerpo: { no_leidas: 0 } } }
}

export const VEHICULO = {
  id: 'v1',
  sucursal_id: 's1',
  origen: 'compra',
  tipo_vehiculo: 'auto',
  marca: 'Volkswagen',
  modelo: 'Gol Trend',
  version: 'Highline 1.6',
  anio: 2015,
  kilometraje: 98000,
  combustible: 'nafta',
  transmision: 'manual',
  carroceria: 'hatchback',
  cilindrada: null,
  color: 'gris',
  color_detalle: null,
  precio: '8500000.00',
  moneda_precio: 'ARS',
  recibe_permuta: true,
  patente: 'AB123CD',
  estado: 'disponible',
  descripcion: null,
  creado_en: '2026-12-01T12:00:00Z',
  actualizado_en: '2026-12-01T12:00:00Z',
  portada_url: null,
}

/** El mismo vehículo como lo ve el dueño: con el costo. */
export const VEHICULO_DUENO = { ...VEHICULO, costo: '7000000.00', moneda_costo: 'ARS' }
