import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { apiFalsa, conSesion, mostrar, SUCURSALES, VEHICULO } from '../../test/utilidades'
import { alConsignante, deudaPorConsignante } from './datosConsignacion'

const CONSIGNADO = { ...VEHICULO, origen: 'consignacion' }

const MARTA = {
  id: 'c9',
  usuario_id: 'u1',
  nombre: 'Marta',
  apellido: 'Gómez',
  dni: null,
  telefono: null,
  email: null,
  notas: null,
  creado_en: '2026-11-03T15:00:00Z',
}

const CONSIGNACION = {
  id: 'k1',
  vehiculo_id: 'v1',
  consignante_id: 'c9',
  tipo_acuerdo: 'porcentaje',
  valor_acuerdo: '10.00',
  moneda: null,
  fecha_inicio: '2026-12-01',
  estado: 'vigente',
  liquidado: false,
  fecha_liquidacion: null,
  monto_liquidado: null,
  moneda_liquidacion: null,
  creado_en: '2026-12-01T12:00:00Z',
  consignante_nombre: 'Marta Gómez',
  vehiculo_nombre: 'Volkswagen Gol Trend 2015',
  a_liquidar: null,
  moneda_a_liquidar: null,
  liquidacion_pendiente: null,
  falta_cotizacion: false,
}

const VENDIDA = { ...CONSIGNACION, estado: 'vendida', a_liquidar: '7650000.00', moneda_a_liquidar: 'ARS' }

const FICHA_VEHICULO = {
  'GET /sucursales': { cuerpo: SUCURSALES },
  'GET /vehiculos/v1/fotos': { cuerpo: [] },
  'GET /vehiculos/v1/precios': { cuerpo: [] },
  'GET /vehiculos/v1/traslados': { cuerpo: [] },
}

const parametros = (url: string) => Object.fromEntries(new URL(url).searchParams)

describe('cuentas', () => {
  it('lo que le queda al consignante según el acuerdo, solo en la moneda del precio', () => {
    const datos = { valor_acuerdo: '10', moneda: 'ARS' as const, fecha_inicio: '', motivo: '' }
    expect(alConsignante({ ...datos, tipo_acuerdo: 'porcentaje' }, '8500000.00', 'ARS')).toBe('7650000.00')
    expect(alConsignante({ ...datos, tipo_acuerdo: 'monto_fijo', valor_acuerdo: '500.000' }, '8500000.00', 'ARS')).toBe('8000000.00')
    expect(alConsignante({ ...datos, tipo_acuerdo: 'precio_pactado', valor_acuerdo: '8.000.000' }, '8500000.00', 'ARS')).toBe('8000000.00')
    expect(alConsignante({ ...datos, tipo_acuerdo: 'monto_fijo', moneda: 'USD' }, '8500000.00', 'ARS')).toBeNull()
  })

  it('suma la deuda por consignante y moneda, y cuenta las que no se pueden calcular', () => {
    const otra = { ...VENDIDA, id: 'k2', a_liquidar: '350000.50' }
    const pendiente = { ...VENDIDA, id: 'k3', a_liquidar: null, moneda_a_liquidar: null, liquidacion_pendiente: 'Falta decidir la permuta' }
    expect(deudaPorConsignante([VENDIDA, otra, pendiente] as never)).toEqual([
      { id: 'c9', nombre: 'Marta Gómez', montos: ['$ 8.000.000,50'], pendientes: 1 },
    ])
  })
})

describe('lista', () => {
  it('muestra los consignados sin acuerdo, la deuda y filtra por estado', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /vehiculos': { cuerpo: [CONSIGNADO] },
      'GET /consignaciones': (p) => {
        const q = parametros(p.url)
        return { cuerpo: q.estado === 'vendida' ? [VENDIDA] : [CONSIGNACION] }
      },
    })
    mostrar('/panel/consignaciones')
    expect(await screen.findByText('Falta el acuerdo')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Cargar acuerdo' })).toHaveAttribute('href', '/panel/consignaciones/nueva?vehiculo=v1')
    expect(await screen.findByText('Le debés a')).toBeInTheDocument()
    expect(screen.getAllByText('$ 7.650.000').length).toBeGreaterThan(0)
    expect(screen.getByText('10 % para la agencia · desde el 1 dic 2026')).toBeInTheDocument()
    expect(parametros(pedidos.find((p) => p.url.includes('/vehiculos'))!.url)).toMatchObject({ sin_acuerdo: 'true' })

    await userEvent.click(screen.getByRole('button', { name: 'A liquidar' }))
    expect(await screen.findAllByText('A liquidar')).not.toHaveLength(0)
    const ultimo = pedidos.filter((p) => p.url.includes('/consignaciones')).at(-1)!
    expect(parametros(ultimo.url)).toMatchObject({ estado: 'vendida', liquidado: 'false' })
  })
})

describe('alta', () => {
  it('muestra cuánto le queda al consignante y guarda el acuerdo', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /vehiculos/v1': { cuerpo: CONSIGNADO },
      'GET /clientes': { cuerpo: [MARTA] },
      'GET /clientes/c9': { cuerpo: MARTA },
      'POST /consignaciones': { status: 201, cuerpo: CONSIGNACION },
      'GET /consignaciones/k1': { cuerpo: CONSIGNACION },
      'GET /consignaciones/k1/cambios': { cuerpo: [] },
    })
    mostrar('/panel/consignaciones/nueva?vehiculo=v1')
    await userEvent.click(await screen.findByRole('button', { name: /Marta Gómez/ }))
    await userEvent.type(screen.getByLabelText('Porcentaje para la agencia'), '10')
    expect(screen.getByText('$ 7.650.000')).toBeInTheDocument()

    // Un precio pactado en dólares no se compara con un precio en pesos.
    await userEvent.click(screen.getByLabelText('Precio pactado'))
    expect(screen.getByLabelText('Monto para el consignante')).toBeInTheDocument()
    expect(screen.queryByText(/al consignante le quedan/)).not.toBeInTheDocument()
    await userEvent.clear(screen.getByLabelText('Monto para el consignante'))
    await userEvent.type(screen.getByLabelText('Monto para el consignante'), '8.000.000')
    await userEvent.click(screen.getByLabelText('Pesos'))
    expect(screen.getByText('$ 8.000.000', { selector: 'strong' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Guardar acuerdo' }))
    expect(await screen.findByText('Acuerdo guardado')).toBeInTheDocument()
    const cuerpo = await pedidos.find((p) => p.method === 'POST')!.json()
    expect(cuerpo).toMatchObject({ vehiculo_id: 'v1', consignante_id: 'c9', tipo_acuerdo: 'precio_pactado', valor_acuerdo: '8000000', moneda: 'ARS' })
  })

  it('un porcentaje no lleva moneda y no puede llegar a 100', async () => {
    apiFalsa({
      ...conSesion(),
      'GET /vehiculos/v1': { cuerpo: CONSIGNADO },
      'GET /clientes': { cuerpo: [MARTA] },
      'GET /clientes/c9': { cuerpo: MARTA },
    })
    mostrar('/panel/consignaciones/nueva?vehiculo=v1')
    await userEvent.click(await screen.findByRole('button', { name: /Marta Gómez/ }))
    expect(screen.queryByText('Moneda')).not.toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Porcentaje para la agencia'), '100')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar acuerdo' }))
    expect(await screen.findByText('El porcentaje tiene que ser menor que 100')).toBeInTheDocument()
  })
})

describe('ficha', () => {
  it('liquida lo que calculó la API, con confirmación', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /consignaciones/k1': { cuerpo: VENDIDA },
      'GET /consignaciones/k1/cambios': { cuerpo: [] },
      'POST /consignaciones/k1/liquidar': { cuerpo: { ...VENDIDA, liquidado: true, monto_liquidado: '7650000.00', moneda_liquidacion: 'ARS' } },
    })
    mostrar('/panel/consignaciones/k1')
    expect(await screen.findByText('$ 7.650.000')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Liquidar' }))
    expect(screen.getByText(/¿Le pagaste \$ 7\.650\.000 a Marta Gómez\?/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Sí, liquidar' }))
    expect(await screen.findByText('Consignación liquidada')).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'POST')!.json()).toEqual({ cotizacion_usd: null })
  })

  it('con monedas distintas pide la cotización para liquidar', async () => {
    const sinCotizacion = { ...VENDIDA, a_liquidar: null, moneda_a_liquidar: null, falta_cotizacion: true, liquidacion_pendiente: 'Hay montos en pesos y en dólares' }
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /consignaciones/k1': { cuerpo: sinCotizacion },
      'GET /consignaciones/k1/cambios': { cuerpo: [] },
      'POST /consignaciones/k1/liquidar': { cuerpo: { ...VENDIDA, liquidado: true } },
    })
    mostrar('/panel/consignaciones/k1')
    await userEvent.type(await screen.findByLabelText('Pesos por dólar'), '1.250')
    await userEvent.click(screen.getByRole('button', { name: 'Liquidar' }))
    await userEvent.click(screen.getByRole('button', { name: 'Sí, liquidar' }))
    expect(await screen.findByText('Consignación liquidada')).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'POST')!.json()).toEqual({ cotizacion_usd: '1250' })
  })

  it('cambia el acuerdo con su motivo, muestra el historial y retira sin vender', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /consignaciones/k1': { cuerpo: CONSIGNACION },
      'GET /vehiculos/v1': { cuerpo: CONSIGNADO },
      'GET /consignaciones/k1/cambios': {
        cuerpo: [
          {
            id: 'x1',
            tipo_acuerdo_anterior: 'porcentaje',
            valor_anterior: '12.00',
            moneda_anterior: null,
            tipo_acuerdo_nuevo: 'porcentaje',
            valor_nuevo: '10.00',
            moneda_nueva: null,
            fecha: '2026-12-05',
            motivo: 'Bajó el precio',
            usuario_id: 'u1',
            usuario_nombre: 'Nacho',
          },
        ],
      },
      'PATCH /consignaciones/k1': { cuerpo: { ...CONSIGNACION, valor_acuerdo: '8.00' } },
      'POST /consignaciones/k1/retirar': { cuerpo: { ...CONSIGNACION, estado: 'retirada' } },
    })
    mostrar('/panel/consignaciones/k1')
    expect(await screen.findByText('Bajó el precio')).toBeInTheDocument()
    expect(screen.getByText('12 % para la agencia', { exact: false })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Cambiar el acuerdo' }))
    const valor = screen.getByLabelText('Porcentaje para la agencia')
    expect(valor).toHaveValue('10')
    await userEvent.clear(valor)
    await userEvent.type(valor, '8')
    await userEvent.type(screen.getByLabelText('Motivo (opcional)'), 'Lo pidió el dueño')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByText('Acuerdo cambiado')).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'PATCH')!.json()).toEqual({
      tipo_acuerdo: 'porcentaje',
      valor_acuerdo: '8',
      moneda: null,
      motivo: 'Lo pidió el dueño',
    })

    await userEvent.click(screen.getByRole('button', { name: 'Retirar sin vender' }))
    expect(screen.getByText(/Sale del stock/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Sí, retirar sin vender' }))
    expect(await screen.findByText('Vehículo retirado')).toBeInTheDocument()
  })
})

describe('ficha del vehículo', () => {
  it('al dueño le avisa que falta el acuerdo', async () => {
    apiFalsa({
      ...conSesion(),
      ...FICHA_VEHICULO,
      'GET /vehiculos/v1': { cuerpo: CONSIGNADO },
      'GET /consignaciones': { cuerpo: [] },
    })
    mostrar('/panel/stock/v1')
    expect(await screen.findByText('Falta el acuerdo de consignación.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Cargar acuerdo' })).toHaveAttribute('href', '/panel/consignaciones/nueva?vehiculo=v1')
  })

  it('con acuerdo, muestra de quién es y lleva a la consignación', async () => {
    apiFalsa({
      ...conSesion(),
      ...FICHA_VEHICULO,
      'GET /vehiculos/v1': { cuerpo: CONSIGNADO },
      'GET /consignaciones': { cuerpo: [CONSIGNACION] },
    })
    mostrar('/panel/stock/v1')
    expect(await screen.findByText('Marta Gómez')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver la consignación' })).toHaveAttribute('href', '/panel/consignaciones/k1')
  })
})
