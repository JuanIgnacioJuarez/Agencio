import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { apiFalsa, conSesion, DUENO, mostrar, SUCURSALES, VEHICULO, VEHICULO_DUENO, VENDEDOR } from '../../test/utilidades'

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

const SENA = {
  id: 's1',
  vehiculo_id: 'v1',
  cliente_id: 'c1',
  usuario_id: 'u1',
  monto: '500000.00',
  moneda: 'ARS',
  fecha: '2026-12-10',
  vencimiento_dias: 7,
  fecha_vencimiento: '2026-12-17',
  estado: 'vigente',
  vencida: true,
  creado_en: '2026-12-10T12:00:00Z',
  cliente_nombre: 'Ana Pérez',
  vehiculo_nombre: 'Volkswagen Gol Trend 2015',
}

const VENTA = {
  id: 'w1',
  vehiculo_id: 'v1',
  cliente_id: 'c1',
  usuario_id: 'u2',
  sucursal_id: 's1',
  presupuesto_id: null,
  sena_id: null,
  precio_final: '8500000.00',
  moneda: 'ARS',
  cotizacion_usd: null,
  fecha: '2026-12-18',
  estado: 'confirmada',
  creado_en: '2026-12-18T12:00:00Z',
  pagos: [{ id: 'g1', tipo: 'contado', monto: '8500000.00', moneda: 'ARS', detalle: null, vehiculo_permuta_id: null, destino_permuta: null }],
  cliente_nombre: 'Ana Pérez',
  vehiculo_nombre: 'Volkswagen Gol Trend 2015',
  vendedor_nombre: 'Lucía',
}

const EQUIPO = [DUENO, VENDEDOR]

describe('lista', () => {
  it('muestra ventas con quién vendió, y señas vencidas para cerrar', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /ventas': { cuerpo: [VENTA] },
      'GET /senas': { cuerpo: [SENA] },
      'POST /senas/s1/devolver': { cuerpo: { ...SENA, estado: 'devuelta' } },
    })
    mostrar('/panel/ventas')
    expect(await screen.findByText('18 dic 2026 · vendió Lucía')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('tab', { name: 'Señas' }))
    expect(await screen.findByText('Vencida')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Devolver' }))
    expect(screen.getByText(/¿Le devolviste \$ 500\.000\?/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Sí, devolver' }))
    expect(await screen.findByText('Seña devuelta')).toBeInTheDocument()
    expect(pedidos.some((p) => p.method === 'POST' && p.url.endsWith('/senas/s1/devolver'))).toBe(true)
  })
})

describe('señar', () => {
  it('registra la seña y vuelve a la ficha del vehículo', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(VENDEDOR),
      'GET /vehiculos/v1': { cuerpo: VEHICULO },
      'GET /clientes/c1': { cuerpo: ANA },
      'POST /senas': { status: 201, cuerpo: SENA },
      'GET /sucursales': { cuerpo: SUCURSALES },
      'GET /vehiculos/v1/fotos': { cuerpo: [] },
      'GET /vehiculos/v1/precios': { cuerpo: [] },
      'GET /vehiculos/v1/traslados': { cuerpo: [] },
    })
    mostrar('/panel/ventas/senas/nueva?vehiculo=v1&cliente=c1')
    await screen.findByText('Ana Pérez')
    await userEvent.type(screen.getByLabelText('Monto'), '500.000')
    await userEvent.click(screen.getByRole('button', { name: 'Registrar seña' }))
    expect(await screen.findByText('Seña registrada')).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'POST')!.json()).toEqual({
      vehiculo_id: 'v1',
      cliente_id: 'c1',
      monto: '500000',
      moneda: 'ARS',
      vencimiento_dias: 7,
    })
  })
})

describe('vender', () => {
  it('con seña aplicada y una permuta que entra al stock', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /usuarios': { cuerpo: EQUIPO },
      'GET /vehiculos/v1': { cuerpo: { ...VEHICULO_DUENO, estado: 'senado' } },
      'GET /clientes/c1': { cuerpo: ANA },
      'GET /senas': { cuerpo: [SENA] },
      'POST /ventas': { status: 201, cuerpo: VENTA },
      'GET /ventas/w1': { cuerpo: { ...VENTA, ganancia: '1500000.00' } },
    })
    mostrar('/panel/ventas/nueva?vehiculo=v1&cliente=c1')
    expect(await screen.findByText('Seña aplicada: $ 500.000.')).toBeInTheDocument()
    expect(screen.getByLabelText('Precio final')).toHaveValue('8500000')

    const pago = within(screen.getByRole('group', { name: 'Pago 1' }))
    await userEvent.selectOptions(pago.getByLabelText('Cómo'), 'Permuta')
    await userEvent.type(pago.getByLabelText('Valor que se le toma'), '3.000.000')
    // 8.500.000 menos la seña y la permuta.
    expect(screen.getByText('Faltan $ 5.000.000 para llegar al precio final.')).toBeInTheDocument()
    await userEvent.type(pago.getByLabelText('Marca'), 'Fiat')
    await userEvent.type(pago.getByLabelText('Modelo'), 'Palio')
    await userEvent.type(pago.getByLabelText('Año'), '2012')
    await userEvent.type(pago.getByLabelText('Kilómetros'), '150.000')
    await userEvent.selectOptions(pago.getByLabelText('Carrocería'), 'Hatchback')
    await userEvent.type(pago.getByLabelText('Precio de venta'), '4.200.000')

    await userEvent.click(screen.getByRole('button', { name: '+ Otro pago' }))
    await userEvent.selectOptions(within(screen.getByRole('group', { name: 'Pago 2' })).getByLabelText('Cómo'), 'Transferencia')
    await userEvent.type(within(screen.getByRole('group', { name: 'Pago 2' })).getByLabelText('Monto'), '5000000')
    expect(screen.queryByText(/para llegar al precio final/)).toBeNull()
    await userEvent.selectOptions(screen.getByLabelText('Vendió'), 'Lucía')

    await userEvent.click(screen.getByRole('button', { name: 'Registrar venta' }))
    expect(await screen.findByRole('heading', { name: 'Venta del Volkswagen Gol Trend 2015' })).toBeInTheDocument()
    expect(screen.getByText('$ 1.500.000')).toBeInTheDocument()
    const cuerpo = await pedidos.find((p) => p.method === 'POST')!.json()
    expect(cuerpo).toMatchObject({ vehiculo_id: 'v1', cliente_id: 'c1', presupuesto_id: null, precio_final: '8500000', usuario_id: 'u2' })
    expect(cuerpo.pagos).toEqual([
      {
        tipo: 'permuta',
        monto: '3000000',
        moneda: 'ARS',
        detalle: null,
        destino: null,
        vehiculo: expect.objectContaining({ marca: 'Fiat', modelo: 'Palio', anio: 2012, kilometraje: 150000, carroceria: 'hatchback', precio: '4200000', estado: 'en_preparacion' }),
      },
      { tipo: 'transferencia', monto: '5000000', moneda: 'ARS', detalle: null, destino: null, vehiculo: null },
    ])
  })

  it('el vendedor no elige quién vendió, y uno señado por otro no se vende', async () => {
    apiFalsa({
      ...conSesion(VENDEDOR),
      'GET /vehiculos/v1': { cuerpo: { ...VEHICULO, estado: 'senado' } },
      'GET /clientes/c1': { cuerpo: ANA },
      'GET /senas': { cuerpo: [] },
    })
    mostrar('/panel/ventas/nueva?vehiculo=v1&cliente=c1')
    expect(await screen.findByText(/señado por otro cliente/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Registrar venta' })).toBeDisabled()
    expect(screen.queryByLabelText('Vendió')).toBeNull()
  })

  it('en la venta de un consignado, el dueño puede dejar la permuta para el consignante sin cargar el auto', async () => {
    apiFalsa({
      ...conSesion(),
      'GET /usuarios': { cuerpo: EQUIPO },
      'GET /vehiculos/v1': { cuerpo: { ...VEHICULO, origen: 'consignacion' } },
      'GET /clientes/c1': { cuerpo: ANA },
    })
    mostrar('/panel/ventas/nueva?vehiculo=v1&cliente=c1')
    const pago = within(await screen.findByRole('group', { name: 'Pago 1' }))
    await userEvent.selectOptions(pago.getByLabelText('Cómo'), 'Permuta')
    expect(pago.getByLabelText('Marca')).toBeInTheDocument()
    await userEvent.selectOptions(pago.getByLabelText('La permuta queda para'), 'El consignante (no entra al stock)')
    expect(pago.queryByLabelText('Marca')).toBeNull()
  })
})

describe('ficha de la venta', () => {
  it('el dueño ve la ganancia, decide la permuta pendiente y anula con confirmación', async () => {
    let actual: object = {
      ...VENTA,
      ganancia: null,
      pagos: [{ id: 'g9', tipo: 'permuta', monto: '3000000.00', moneda: 'ARS', detalle: 'Palio', vehiculo_permuta_id: null, destino_permuta: null }],
    }
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /ventas/w1': () => ({ cuerpo: actual }),
      'POST /ventas/w1/permutas/g9': () => {
        actual = { ...actual, pagos: [{ id: 'g9', tipo: 'permuta', monto: '3000000.00', moneda: 'ARS', detalle: 'Palio', vehiculo_permuta_id: 'v9', destino_permuta: 'agencia' }] }
        return { cuerpo: actual }
      },
      'POST /ventas/w1/anular': () => {
        actual = { ...actual, estado: 'anulada' }
        return { cuerpo: actual }
      },
    })
    mostrar('/panel/ventas/w1')
    expect(await screen.findByText(/No se puede calcular: falta el costo/)).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Para la agencia' }))
    expect(await screen.findByRole('link', { name: 'Entró al stock: ver el vehículo' })).toHaveAttribute('href', '/panel/stock/v9')
    expect(await pedidos.find((p) => p.url.endsWith('/permutas/g9'))!.json()).toEqual({ destino: 'agencia' })

    await userEvent.click(screen.getByRole('button', { name: 'Anular la venta' }))
    expect(pedidos.some((p) => p.url.endsWith('/anular'))).toBe(false)
    await userEvent.click(screen.getByRole('button', { name: 'Sí, anular la venta' }))
    expect(await screen.findByText('Venta anulada')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Anular la venta' })).toBeNull()
  })

  it('el vendedor no ve ganancia ni anular, y la permuta pendiente la decide el dueño', async () => {
    apiFalsa({
      ...conSesion(VENDEDOR),
      'GET /ventas/w1': {
        cuerpo: { ...VENTA, pagos: [{ id: 'g9', tipo: 'permuta', monto: '3000000.00', moneda: 'ARS', detalle: null, vehiculo_permuta_id: null, destino_permuta: null }] },
      },
    })
    mostrar('/panel/ventas/w1')
    expect(await screen.findByText('Pendiente: el dueño decide para quién queda.')).toBeInTheDocument()
    expect(screen.queryByText('Ganancia')).toBeNull()
    expect(screen.queryByRole('button', { name: 'Anular la venta' })).toBeNull()
  })
})

describe('ficha del vehículo', () => {
  it('señado: muestra la seña con sus acciones', async () => {
    apiFalsa({
      ...conSesion(),
      'GET /sucursales': { cuerpo: SUCURSALES },
      'GET /vehiculos/v1': { cuerpo: { ...VEHICULO_DUENO, estado: 'senado' } },
      'GET /vehiculos/v1/fotos': { cuerpo: [] },
      'GET /vehiculos/v1/precios': { cuerpo: [] },
      'GET /vehiculos/v1/traslados': { cuerpo: [] },
      'GET /senas': { cuerpo: [SENA] },
    })
    mostrar('/panel/stock/v1')
    expect(await screen.findByText('Seña vigente')).toBeInTheDocument()
    expect(screen.getByText('Venció el 17 dic 2026.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Vender' })).toHaveAttribute('href', '/panel/ventas/nueva?vehiculo=v1&cliente=c1')
    expect(screen.queryByRole('link', { name: 'Señar' })).toBeNull()
  })
})
