import { describe, expect, it, vi } from 'vitest'
import { guardarToken } from '../sesion/token'
import { apiFalsa } from '../test/utilidades'
import { api, ErrorApi } from './cliente'

/** El error con el que falla una llamada (y que falle). */
async function error(llamada: Promise<unknown>): Promise<ErrorApi> {
  try {
    await llamada
  } catch (e) {
    expect(e).toBeInstanceOf(ErrorApi)
    return e as ErrorApi
  }
  throw new Error('La llamada no falló')
}

describe('api', () => {
  it('manda el token y el cuerpo en JSON', async () => {
    guardarToken('token-de-prueba')
    const { pedidos } = apiFalsa({ 'POST /clientes': { status: 201, cuerpo: { id: 'c1' } } })
    const creado = await api<{ id: string }>('/clientes', { metodo: 'POST', cuerpo: { nombre: 'Ana' } })
    expect(creado).toEqual({ id: 'c1' })
    expect(pedidos[0].headers.get('Authorization')).toBe('Bearer token-de-prueba')
    expect(pedidos[0].headers.get('Content-Type')).toBe('application/json')
    expect(await pedidos[0].json()).toEqual({ nombre: 'Ana' })
  })

  it('sin sesión no manda Authorization, y omite los parámetros vacíos', async () => {
    const { pedidos } = apiFalsa({ 'GET /vehiculos': { cuerpo: [] } })
    await api('/vehiculos', { params: { texto: 'gol', estado: '', limite: 20, moneda: undefined } })
    expect(pedidos[0].headers.has('Authorization')).toBe(false)
    expect(new URL(pedidos[0].url).search).toBe('?texto=gol&limite=20')
  })

  it('un 204 no tiene cuerpo', async () => {
    apiFalsa({ 'POST /auth/cambiar-password': { status: 204 } })
    await expect(api('/auth/cambiar-password', { metodo: 'POST', cuerpo: {} })).resolves.toBeUndefined()
  })

  it('el mensaje de error es el de la API', async () => {
    apiFalsa({ 'GET /usuarios': { status: 403, cuerpo: { detail: 'Solo el dueño de la agencia puede hacer esto' } } })
    const e = await error(api('/usuarios'))
    expect([e.status, e.message, e.motivo]).toEqual([403, 'Solo el dueño de la agencia puede hacer esto', null])
  })

  it('lee el motivo de un 403', async () => {
    apiFalsa({ 'GET /vehiculos': { status: 403, cuerpo: { detail: 'Cambiá la contraseña' }, headers: { 'X-Motivo': 'cambiar_password' } } })
    expect((await error(api('/vehiculos'))).motivo).toBe('cambiar_password')
  })

  it('un 422 queda por campo, sin el prefijo de Pydantic', async () => {
    const detail = [
      { loc: ['body', 'email'], msg: 'value is not a valid email address', type: 'value_error' },
      { loc: ['body'], msg: 'Value error, La agencia necesita nombre', type: 'value_error' },
    ]
    apiFalsa({ 'PATCH /agencia': { status: 422, cuerpo: { detail } } })
    const e = await error(api('/agencia', { metodo: 'PATCH', cuerpo: {} }))
    expect(e.campos).toEqual({ email: 'value is not a valid email address', datos: 'La agencia necesita nombre' })
    expect(e.message).toBe('value is not a valid email address')
  })

  it('sin conexión o con un error del servidor, un mensaje para la persona', async () => {
    apiFalsa({ 'GET /metricas': { status: 502 } })
    expect((await error(api('/metricas'))).message).toMatch(/Algo falló/)
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const e = await error(api('/metricas'))
    expect([e.status, e.message]).toEqual([0, expect.stringMatching(/No se pudo conectar/)])
  })
})
