import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { apiFalsa, conSesion, mostrar } from '../../test/utilidades'

const COSTO = {
  id: 'n1',
  tipo: 'costo_pendiente',
  vehiculo_id: 'v1',
  mensaje: 'Falta el costo del Volkswagen Gol Trend 2015',
  leida: false,
  creado_en: '2026-12-20T12:00:00Z',
}
const ACUERDO = { ...COSTO, id: 'n2', tipo: 'acuerdo_pendiente', vehiculo_id: 'v2', mensaje: 'Falta el acuerdo del Ford Focus 2016' }

describe('notificaciones', () => {
  it('la banda muestra cuántas hay sin leer y lleva a la lista', async () => {
    apiFalsa({ ...conSesion(), 'GET /notificaciones/resumen': { cuerpo: { no_leidas: 120 } }, 'GET /notificaciones': { cuerpo: [] } })
    mostrar('/panel/textos/nada')
    const contador = await screen.findByRole('link', { name: 'Notificaciones: 120 sin leer' })
    expect(contador).toHaveTextContent('99+')
    await userEvent.click(contador)
    expect(await screen.findByRole('heading', { name: 'Notificaciones' })).toBeInTheDocument()
  })

  it('tocar un aviso lo marca leído y lleva a resolverlo; se pueden marcar todos', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /notificaciones/resumen': { cuerpo: { no_leidas: 2 } },
      'GET /notificaciones': { cuerpo: [COSTO, ACUERDO] },
      'POST /notificaciones/n2/leida': { status: 204 },
      'POST /notificaciones/leidas': { status: 204 },
      'GET /vehiculos/v2': { cuerpo: {} },
      'GET /vehiculos': { cuerpo: [] },
      'GET /clientes': { cuerpo: [] },
    })
    const router = mostrar('/panel/notificaciones')
    expect(await screen.findByText('2 sin leer.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Marcar todas leídas' }))
    expect(await screen.findByText('Todas leídas')).toBeInTheDocument()
    expect(pedidos.some((p) => p.method === 'POST' && p.url.endsWith('/notificaciones/leidas'))).toBe(true)

    await userEvent.click(screen.getByRole('button', { name: /Falta el acuerdo del Ford Focus/ }))
    expect(pedidos.some((p) => p.method === 'POST' && p.url.endsWith('/notificaciones/n2/leida'))).toBe(true)
    expect(router.state.location.pathname + router.state.location.search).toBe('/panel/consignaciones/nueva?vehiculo=v2')
  })
})
