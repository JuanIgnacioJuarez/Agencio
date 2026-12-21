import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiFalsa, conSesion, mostrar, VEHICULO, VENDEDOR } from '../../test/utilidades'

const ANA = {
  id: 'c1',
  usuario_id: 'u1',
  nombre: 'Ana',
  apellido: 'Pérez',
  dni: null,
  telefono: '261 15-555-0000',
  email: null,
  notas: null,
  creado_en: '2026-11-03T15:00:00Z',
}

const PRESUPUESTO = {
  id: 'p1',
  numero: 7,
  vehiculo_id: 'v1',
  cliente_id: 'c1',
  usuario_id: 'u1',
  sucursal_id: 's1',
  precio: '8500000.00',
  moneda: 'ARS',
  validez_dias: 7,
  fecha_emision: '2026-12-20',
  fecha_vencimiento: '2026-12-27',
  estado: 'vigente',
  observaciones: null,
  token_publico: 'tok123',
  creado_en: '2026-12-20T12:00:00Z',
  cotizacion_usd: null,
  sena: null,
  pagos: [],
  saldo: '8500000.00',
  cliente_nombre: 'Ana Pérez',
  vehiculo_nombre: 'Volkswagen Gol Trend 2015',
  link: 'http://localhost:5173/p/tok123',
}

afterEach(() => vi.restoreAllMocks())

describe('lista', () => {
  it('filtra por estado desde la URL', async () => {
    const { pedidos } = apiFalsa({ ...conSesion(), 'GET /presupuestos': { cuerpo: [PRESUPUESTO] } })
    mostrar('/panel/presupuestos')
    expect(await screen.findByText('Ana Pérez')).toBeInTheDocument()
    expect(screen.getByText('N.º 0007 · 20 dic 2026')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Vencidos' }))
    await expect.poll(() => pedidos.some((p) => new URL(p.url).searchParams.get('estado') === 'vencido')).toBe(true)
  })
})

describe('armar', () => {
  it('con vehículo y cliente elegidos, toma el precio de la ficha y detalla los pagos', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /vehiculos/v1': { cuerpo: VEHICULO },
      'GET /clientes/c1': { cuerpo: ANA },
      'POST /presupuestos': { status: 201, cuerpo: PRESUPUESTO },
      'GET /presupuestos/p1': { cuerpo: PRESUPUESTO },
    })
    mostrar('/panel/presupuestos/nuevo?vehiculo=v1&cliente=c1')
    expect(await screen.findByLabelText('Precio')).toHaveValue('8500000')
    expect(await screen.findByText('Ana Pérez')).toBeInTheDocument()

    await userEvent.click(screen.getByLabelText('Detallar cómo paga'))
    await userEvent.type(screen.getByLabelText('Monto'), '5.000.000')
    expect(screen.getByText('Faltan $ 3.500.000 para llegar al precio.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '+ Otro pago' }))
    const segundo = within(screen.getByRole('group', { name: 'Pago 2' }))
    await userEvent.selectOptions(segundo.getByLabelText('Cómo'), 'Permuta')
    await userEvent.type(segundo.getByLabelText('Monto'), '3500000')
    await userEvent.type(segundo.getByLabelText('Detalle'), 'Gol 2012')
    expect(screen.queryByText(/para llegar al precio/)).toBeNull()

    await userEvent.click(screen.getByRole('button', { name: 'Armar presupuesto' }))
    expect(await screen.findByRole('heading', { name: 'Presupuesto 0007' })).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'POST')!.json()).toEqual({
      vehiculo_id: 'v1',
      cliente_id: 'c1',
      precio: '8500000',
      moneda: 'ARS',
      validez_dias: 7,
      observaciones: null,
      pagos: [
        { tipo: 'contado', monto: '5000000', moneda: 'ARS', detalle: null },
        { tipo: 'permuta', monto: '3500000', moneda: 'ARS', detalle: 'Gol 2012' },
      ],
      cotizacion_usd: null,
    })
  })

  it('busca el vehículo y crea el cliente en el momento', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(VENDEDOR),
      'GET /vehiculos': { cuerpo: [VEHICULO, { ...VEHICULO, id: 'v2', modelo: 'Vendido', estado: 'vendido' }] },
      'GET /vehiculos/v1': { cuerpo: VEHICULO },
      'GET /clientes': { cuerpo: [] },
      'POST /clientes': { status: 201, cuerpo: { ...ANA, id: 'c9', nombre: 'Rocío', apellido: 'Díaz' } },
      'GET /clientes/c9': { cuerpo: { ...ANA, id: 'c9', nombre: 'Rocío', apellido: 'Díaz' } },
    })
    mostrar('/panel/presupuestos/nuevo')
    await userEvent.type(await screen.findByLabelText('Buscar el vehículo'), 'gol')
    // Uno vendido no se ofrece.
    await userEvent.click(await screen.findByRole('button', { name: /Volkswagen Gol Trend 2015/ }))
    expect(screen.queryByText(/Vendido/)).toBeNull()

    await userEvent.click(await screen.findByRole('button', { name: '+ Cliente nuevo' }))
    await userEvent.type(screen.getByLabelText('Nombre'), 'Rocío')
    await userEvent.type(screen.getByLabelText('Apellido'), 'Díaz')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cliente' }))
    expect(await screen.findByText('Rocío Díaz')).toBeInTheDocument()
    expect(await screen.findByLabelText('Precio')).toHaveValue('8500000')
    expect(await pedidos.find((p) => p.method === 'POST')!.json()).toEqual({ nombre: 'Rocío', apellido: 'Díaz', telefono: null })
  })

  it('si la API no lo deja, dice por qué', async () => {
    apiFalsa({
      ...conSesion(),
      'GET /vehiculos/v1': { cuerpo: { ...VEHICULO, estado: 'senado' } },
      'GET /clientes/c1': { cuerpo: ANA },
      'POST /presupuestos': { status: 409, cuerpo: { detail: 'El vehículo está señado por otro cliente: solo se le presupuesta a quien señó' } },
    })
    mostrar('/panel/presupuestos/nuevo?vehiculo=v1&cliente=c1')
    expect(await screen.findByText(/la seña se descuenta sola/)).toBeInTheDocument()
    await userEvent.click(await screen.findByRole('button', { name: 'Armar presupuesto' }))
    expect(await screen.findByText(/señado por otro cliente/)).toBeInTheDocument()
  })
})

describe('ficha', () => {
  it('manda el link por WhatsApp al número del cliente, lo copia y baja el PDF', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /presupuestos/p1': { cuerpo: PRESUPUESTO },
      'GET /clientes/c1': { cuerpo: ANA },
      'GET /presupuestos/p1/pdf': () => new Response('%PDF', { headers: { 'Content-Type': 'application/pdf' } }),
    })
    const escribir = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: escribir }, configurable: true })
    const crearUrl = vi.fn(() => 'blob:pdf')
    Object.assign(URL, { createObjectURL: crearUrl, revokeObjectURL: vi.fn() })
    const clic = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    mostrar('/panel/presupuestos/p1')
    const whatsapp = await screen.findByRole('link', { name: 'Mandar por WhatsApp' })
    await expect.poll(() => whatsapp.getAttribute('href')).toContain('https://wa.me/5492615550000?text=')
    expect(decodeURIComponent(whatsapp.getAttribute('href')!)).toContain(
      'Hola Ana, te paso el presupuesto del Volkswagen Gol Trend 2015: http://localhost:5173/p/tok123',
    )

    await userEvent.click(screen.getByRole('button', { name: 'Copiar link' }))
    expect(escribir).toHaveBeenCalledWith('http://localhost:5173/p/tok123')
    expect(await screen.findByText('Link copiado')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Descargar PDF' }))
    await expect.poll(() => clic.mock.calls.length).toBe(1)
    expect(crearUrl).toHaveBeenCalled()
    expect(pedidos.some((p) => p.url.endsWith('/presupuestos/p1/pdf'))).toBe(true)
  })

  it('muestra la seña y el saldo, y marca la respuesta del cliente', async () => {
    const conSena = {
      ...PRESUPUESTO,
      sena: { id: 's1', monto: '500000.00', moneda: 'ARS' },
      saldo: '8000000.00',
    }
    let actual = conSena
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /presupuestos/p1': () => ({ cuerpo: actual }),
      'GET /clientes/c1': { cuerpo: ANA },
      'POST /presupuestos/p1/rechazar': () => {
        actual = { ...conSena, estado: 'rechazado' }
        return { cuerpo: actual }
      },
    })
    mostrar('/panel/presupuestos/p1')
    expect(await screen.findByText('− $ 500.000')).toBeInTheDocument()
    expect(screen.getByText('$ 8.000.000')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'No lo tomó' }))
    expect(pedidos.some((p) => p.url.endsWith('/rechazar'))).toBe(false)
    await userEvent.click(screen.getByRole('button', { name: 'Sí, no lo tomó' }))
    expect(await screen.findByText('Presupuesto rechazado')).toBeInTheDocument()
    expect(screen.getByText('Rechazado')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Lo aceptó' })).toBeNull()
  })

  it('uno vencido ofrece armar otro', async () => {
    apiFalsa({ ...conSesion(), 'GET /presupuestos/p1': { cuerpo: { ...PRESUPUESTO, estado: 'vencido' } }, 'GET /clientes/c1': { cuerpo: ANA } })
    mostrar('/panel/presupuestos/p1')
    expect(await screen.findByRole('link', { name: 'Armar otro' })).toHaveAttribute('href', '/panel/presupuestos/nuevo?vehiculo=v1&cliente=c1')
    expect(screen.queryByRole('button', { name: 'Lo aceptó' })).toBeNull()
  })
})
