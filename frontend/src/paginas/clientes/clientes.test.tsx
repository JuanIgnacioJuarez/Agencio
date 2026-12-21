import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { apiFalsa, conSesion, DUENO, mostrar, VENDEDOR } from '../../test/utilidades'

const ANA = {
  id: 'c1',
  usuario_id: 'u2',
  nombre: 'Ana',
  apellido: 'Pérez',
  dni: '30123456',
  telefono: '261 15-555-0000',
  email: 'ana@correo.com',
  notas: 'Busca una SUV.',
  creado_en: '2026-11-03T15:00:00Z',
}
const JUAN = { ...ANA, id: 'c2', nombre: 'Juan', apellido: 'Gómez', dni: null, telefono: '4555000', email: null, notas: null }
const EQUIPO = [DUENO, VENDEDOR, { ...VENDEDOR, id: 'u3', nombre: 'Pablo', activo: false }]

/** Lo que pide la ficha del cliente, sin operaciones. */
function ficha(cliente: object = ANA) {
  return {
    'GET /clientes/c1': { cuerpo: cliente },
    'GET /usuarios': { cuerpo: EQUIPO },
    'GET /ventas': { cuerpo: [] },
    'GET /senas': { cuerpo: [] },
    'GET /presupuestos': { cuerpo: [] },
  }
}

describe('lista de clientes', () => {
  it('busca y deja escribir por WhatsApp sin entrar', async () => {
    const { pedidos } = apiFalsa({ ...conSesion(), 'GET /clientes': { cuerpo: [ANA, JUAN] }, 'GET /usuarios': { cuerpo: EQUIPO } })
    mostrar('/panel/clientes')
    expect(await screen.findByText('Ana Pérez')).toBeInTheDocument()
    expect(screen.getByText('261 15-555-0000')).toBeInTheDocument()
    expect(screen.getByText('DNI 30.123.456 · Atiende Lucía')).toBeInTheDocument()
    expect(screen.getByText('Atiende Lucía')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'WhatsApp a Ana Pérez' })).toHaveAttribute('href', 'https://wa.me/5492615550000')
    // Sin código de área no se arma el link.
    expect(screen.queryByRole('link', { name: 'WhatsApp a Juan Gómez' })).toBeNull()

    await userEvent.type(screen.getByRole('searchbox', { name: 'Buscar clientes' }), '30.123')
    await screen.findByText('Ana Pérez')
    await expect.poll(() => pedidos.some((p) => new URL(p.url).searchParams.get('buscar') === '30.123')).toBe(true)
  })

  it('al vendedor no le pide el equipo', async () => {
    const { pedidos } = apiFalsa({ ...conSesion(VENDEDOR), 'GET /clientes': { cuerpo: [ANA] } })
    mostrar('/panel/clientes')
    expect(await screen.findByText('Ana Pérez')).toBeInTheDocument()
    expect(screen.getByText('Los que cargaste vos.')).toBeInTheDocument()
    expect(screen.queryByText(/Atiende/)).toBeNull()
    expect(pedidos.some((p) => p.url.includes('/usuarios'))).toBe(false)
  })
})

describe('alta', () => {
  it('guarda con lo mínimo y manda vacíos como null', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'POST /clientes': { status: 201, cuerpo: { ...JUAN, id: 'c1' } },
      ...ficha(JUAN),
    })
    mostrar('/panel/clientes/nuevo')
    await userEvent.click(await screen.findByRole('button', { name: 'Guardar cliente' }))
    expect(screen.getByText('Poné el nombre')).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Nombre'), 'Juan')
    await userEvent.type(screen.getByLabelText('Apellido'), 'Gómez ')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cliente' }))
    expect(await screen.findByText('Cliente guardado')).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'POST')!.json()).toEqual({
      nombre: 'Juan',
      apellido: 'Gómez',
      dni: null,
      telefono: null,
      email: null,
      notas: null,
    })
  })

  it('un DNI repetido se marca en el campo', async () => {
    apiFalsa({
      ...conSesion(VENDEDOR),
      'POST /clientes': {
        status: 409,
        cuerpo: { detail: 'Ya hay un cliente con ese DNI cargado por otro vendedor: pedile al dueño que te lo asigne' },
      },
    })
    mostrar('/panel/clientes/nuevo')
    await userEvent.type(await screen.findByLabelText('Nombre'), 'Ana')
    await userEvent.type(screen.getByLabelText('Apellido'), 'Pérez')
    await userEvent.type(screen.getByLabelText('DNI'), '30.123.456')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cliente' }))
    expect(await screen.findByText(/pedile al dueño que te lo asigne/)).toBeInTheDocument()
    expect(screen.getByLabelText('DNI')).toHaveAttribute('aria-invalid', 'true')
  })
})

describe('ficha', () => {
  it('muestra el contacto y lo que tiene con la agencia', async () => {
    apiFalsa({
      ...conSesion(),
      ...ficha(),
      'GET /ventas': { cuerpo: [] },
      'GET /senas': {
        cuerpo: [
          { id: 's1', vehiculo_id: 'v1', cliente_id: 'c1', usuario_id: 'u2', monto: '500000.00', moneda: 'ARS', fecha: '2026-12-01', vencimiento_dias: 7, fecha_vencimiento: '2026-12-08', estado: 'vigente', vencida: true, creado_en: '2026-12-01T12:00:00Z', cliente_nombre: 'Ana Pérez', vehiculo_nombre: 'Volkswagen Gol Trend 2015' },
        ],
      },
      'GET /presupuestos': {
        cuerpo: [{ id: 'p1', numero: 7, vehiculo_id: 'v1', cliente_id: 'c1', precio: '8500000.00', moneda: 'ARS', fecha_emision: '2026-11-20', estado: 'vigente', cliente_nombre: 'Ana Pérez', vehiculo_nombre: 'Volkswagen Gol Trend 2015' }],
      },
    })
    mostrar('/panel/clientes/c1')
    expect(await screen.findByRole('heading', { name: 'Ana Pérez' })).toBeInTheDocument()
    expect(screen.getByText(/atiende Lucía/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'WhatsApp' })).toHaveAttribute('href', 'https://wa.me/5492615550000')
    expect(screen.getByRole('link', { name: 'Llamar' })).toHaveAttribute('href', 'tel:261155550000')
    expect(screen.getByText('30.123.456')).toBeInTheDocument()

    const senas = screen.getByRole('region', { name: 'Señas' })
    expect(await within(senas).findByText('Volkswagen Gol Trend 2015')).toBeInTheDocument()
    expect(within(senas).getByText('Vencida')).toBeInTheDocument()
    expect(within(senas).getByText('Seña · 1 dic 2026')).toBeInTheDocument()
    const presupuestos = screen.getByRole('region', { name: 'Presupuestos' })
    expect(await within(presupuestos).findByText('Presupuesto 0007 · 20 nov 2026')).toBeInTheDocument()
    expect(within(presupuestos).getByText('$ 8.500.000')).toBeInTheDocument()
    expect(within(screen.getByRole('region', { name: 'Compras' })).getByText('Todavía no compró.')).toBeInTheDocument()
  })

  it('un cliente ajeno no existe', async () => {
    apiFalsa({ ...conSesion(VENDEDOR), 'GET /clientes/c9': { status: 404, cuerpo: { detail: 'Cliente no encontrado' } } })
    mostrar('/panel/clientes/c9')
    expect(await screen.findByText('Cliente no encontrado')).toBeInTheDocument()
  })
})

describe('edición', () => {
  it('el dueño lo pasa a otro vendedor y manda solo lo que cambió', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      ...ficha(),
      'PATCH /clientes/c1': { cuerpo: { ...ANA, usuario_id: 'u1', notas: null } },
    })
    mostrar('/panel/clientes/c1/editar')
    const vendedor = await screen.findByLabelText('Vendedor')
    // Uno de baja no aparece para asignar.
    expect(within(vendedor).queryByText(/Pablo/)).toBeNull()
    await userEvent.selectOptions(vendedor, 'Nacho (dueño)')
    await userEvent.clear(screen.getByLabelText('Lo que conviene recordar'))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('Cambios guardados')).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'PATCH')!.json()).toEqual({ usuario_id: 'u1', notas: null })
  })

  it('el vendedor no ve a quién asignarlo', async () => {
    apiFalsa({ ...conSesion(VENDEDOR), 'GET /clientes/c1': { cuerpo: ANA } })
    mostrar('/panel/clientes/c1/editar')
    expect(await screen.findByLabelText('Nombre')).toHaveValue('Ana')
    expect(screen.queryByLabelText('Vendedor')).toBeNull()
  })
})
