import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { apiFalsa, conSesion, mostrar, SUCURSALES, VEHICULO, VEHICULO_DUENO, VENDEDOR, type Pedido } from '../../test/utilidades'

function consultas(pedidos: Pedido[], ruta: string) {
  return pedidos.filter((p) => p.method === 'GET' && new URL(p.url).pathname === ruta).map((p) => new URL(p.url).searchParams)
}

describe('lista del stock', () => {
  it('muestra cada vehículo con su precio y busca al dejar de escribir', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /sucursales': { cuerpo: SUCURSALES },
      'GET /vehiculos': (p) => ({ cuerpo: new URL(p.url).searchParams.get('buscar') === 'cronos' ? [] : [VEHICULO_DUENO] }),
    })
    mostrar('/panel/stock')
    const fila = await screen.findByRole('link', { name: /Volkswagen Gol Trend/ })
    expect(fila).toHaveTextContent('$ 8.500.000')
    expect(fila).toHaveTextContent('98.000 km')
    expect(fila).toHaveTextContent('Casa central') // hay más de una sucursal

    await userEvent.type(screen.getByLabelText('Buscar en el stock'), 'cronos')
    expect(await screen.findByText('No hay vehículos con esos filtros.')).toBeInTheDocument()
    // Una sola búsqueda con el texto completo, no una por letra.
    expect(consultas(pedidos, '/vehiculos').map((q) => q.get('buscar'))).toEqual([null, 'cronos'])
  })

  it('filtra por estado y pide de a páginas', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /sucursales': { cuerpo: SUCURSALES },
      'GET /vehiculos': { cuerpo: [VEHICULO] },
    })
    mostrar('/panel/stock')
    await screen.findByText('Volkswagen Gol Trend')
    await userEvent.click(screen.getByRole('button', { name: 'Señados' }))
    await waitFor(() => expect(consultas(pedidos, '/vehiculos').at(-1)?.get('estado')).toBe('senado'))
    expect(consultas(pedidos, '/vehiculos').at(-1)?.get('limite')).toBe('30')
    // Con menos de una página completa, no hay "Cargar más".
    expect(screen.queryByRole('button', { name: 'Cargar más' })).toBeNull()
  })
})

describe('ficha', () => {
  const historial = {
    'GET /vehiculos/v1/fotos': { cuerpo: [] },
    'GET /vehiculos/v1/precios': {
      cuerpo: [
        {
          id: 'c1',
          precio_anterior: '9000000.00',
          moneda_anterior: 'ARS',
          precio_nuevo: '8500000.00',
          moneda_nueva: 'ARS',
          usuario_id: 'u2',
          usuario_nombre: 'Lucía',
          fecha: '2026-12-10T12:00:00Z',
        },
      ],
    },
    'GET /vehiculos/v1/traslados': { cuerpo: [] },
    'GET /sucursales': { cuerpo: SUCURSALES },
  }

  it('el dueño ve el costo y puede archivar o borrar', async () => {
    apiFalsa({ ...conSesion(), ...historial, 'GET /vehiculos/v1': { cuerpo: VEHICULO_DUENO } })
    mostrar('/panel/stock/v1')
    expect(await screen.findByText('$ 7.000.000')).toBeInTheDocument()
    expect(await screen.findByText((_, el) => el?.tagName === 'P' && el.textContent === '$ 9.000.000 → $ 8.500.000')).toBeInTheDocument()
    expect(screen.getByText(/Lucía/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Archivar' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Borrar' })).toBeInTheDocument()
  })

  it('al dueño le avisa si falta el costo', async () => {
    apiFalsa({ ...conSesion(), ...historial, 'GET /vehiculos/v1': { cuerpo: { ...VEHICULO_DUENO, costo: null, moneda_costo: null } } })
    mostrar('/panel/stock/v1')
    expect(await screen.findByText('Falta el costo.')).toBeInTheDocument()
  })

  it('el vendedor no ve costo ni las acciones del dueño', async () => {
    apiFalsa({ ...conSesion(VENDEDOR), ...historial, 'GET /vehiculos/v1': { cuerpo: VEHICULO } })
    mostrar('/panel/stock/v1')
    await screen.findByRole('heading', { name: /Volkswagen Gol Trend/ })
    expect(screen.queryByText(/costo/i)).toBeNull()
    expect(screen.queryByRole('button', { name: 'Archivar' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Borrar' })).toBeNull()
    expect(screen.getByRole('link', { name: 'Editar' })).toBeInTheDocument()
  })

  it('un vehículo señado no se edita pero se puede trasladar', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      ...historial,
      'GET /vehiculos/v1': { cuerpo: { ...VEHICULO_DUENO, estado: 'senado' } },
      'POST /vehiculos/v1/traslados': { cuerpo: { ...VEHICULO_DUENO, estado: 'senado', sucursal_id: 's2' } },
    })
    mostrar('/panel/stock/v1')
    expect(await screen.findByText('Un vehículo señado no se edita.')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Editar' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Borrar' })).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Trasladar' }))
    // Hay una sola sucursal más: queda elegida.
    expect(screen.getByLabelText('Trasladar a')).toHaveValue('s2')
    await userEvent.click(within(screen.getByLabelText('Trasladar a').closest('div.space-y-4') as HTMLElement).getByRole('button', { name: 'Trasladar' }))
    expect(await screen.findByText('Vehículo trasladado')).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'POST')!.json()).toEqual({ sucursal_destino_id: 's2' })
  })
})

describe('alta y edición', () => {
  it('carga un vehículo con el precio como se escribe en Argentina', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /sucursales': { cuerpo: SUCURSALES },
      'POST /vehiculos': { status: 201, cuerpo: { ...VEHICULO_DUENO, id: 'v9' } },
      'GET /vehiculos/v9': { cuerpo: { ...VEHICULO_DUENO, id: 'v9' } },
      'GET /vehiculos/v9/fotos': { cuerpo: [] },
      'GET /vehiculos/v9/precios': { cuerpo: [] },
      'GET /vehiculos/v9/traslados': { cuerpo: [] },
    })
    mostrar('/panel/stock/nuevo')
    await userEvent.click(await screen.findByLabelText('Moto'))
    await userEvent.type(screen.getByLabelText('Marca'), 'Honda')
    await userEvent.type(screen.getByLabelText('Modelo'), 'Wave')
    await userEvent.type(screen.getByLabelText('Año'), '2022')
    await userEvent.type(screen.getByLabelText('Kilómetros'), '12.000')
    await userEvent.selectOptions(screen.getByLabelText('Carrocería'), 'Calle')
    await userEvent.selectOptions(screen.getByLabelText('Color'), 'Rojo')
    await userEvent.click(within(screen.getByRole('group', { name: 'Moneda' })).getByLabelText('Pesos'))
    await userEvent.type(screen.getByLabelText('Precio de venta'), '2.300.000')

    // En una moto la cilindrada es obligatoria.
    await userEvent.click(screen.getByRole('button', { name: 'Cargar vehículo' }))
    expect(await screen.findByText('En las motos es obligatoria')).toBeInTheDocument()
    expect(pedidos.some((p) => p.method === 'POST')).toBe(false)

    await userEvent.type(screen.getByLabelText('Cilindrada (cc)'), '110')
    await userEvent.click(screen.getByRole('button', { name: 'Cargar vehículo' }))
    await screen.findByText('Vehículo cargado')
    expect(await pedidos.find((p) => p.method === 'POST')!.json()).toEqual({
      sucursal_id: 's1',
      origen: 'compra',
      tipo_vehiculo: 'moto',
      marca: 'Honda',
      modelo: 'Wave',
      version: null,
      anio: 2022,
      kilometraje: 12000,
      combustible: 'nafta',
      transmision: 'manual',
      carroceria: 'calle',
      cilindrada: 110,
      color: 'rojo',
      color_detalle: null,
      precio: '2300000',
      moneda_precio: 'ARS',
      recibe_permuta: false,
      patente: null,
      descripcion: null,
      costo: null,
      moneda_costo: null,
    })
  })

  it('el vendedor no ve el costo y al editar manda solo lo que cambió', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(VENDEDOR),
      'GET /sucursales': { cuerpo: SUCURSALES },
      'GET /vehiculos/v1': { cuerpo: VEHICULO },
      'PATCH /vehiculos/v1': { cuerpo: { ...VEHICULO, precio: '8200000.00' } },
      'GET /vehiculos/v1/fotos': { cuerpo: [] },
      'GET /vehiculos/v1/precios': { cuerpo: [] },
      'GET /vehiculos/v1/traslados': { cuerpo: [] },
    })
    mostrar('/panel/stock/v1/editar')
    const precio = await screen.findByLabelText('Precio de venta')
    expect(precio).toHaveValue('8500000')
    expect(screen.queryByLabelText('Costo')).toBeNull()
    expect(screen.getByText('Si lo cambiás, le llega un aviso al dueño.')).toBeInTheDocument()

    await userEvent.clear(precio)
    await userEvent.type(precio, '8.200.000')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await screen.findByText('Cambios guardados')
    expect(await pedidos.find((p) => p.method === 'PATCH')!.json()).toEqual({ precio: '8200000', moneda_precio: 'ARS' })
  })

  it('el dueño carga el costo pendiente', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /sucursales': { cuerpo: SUCURSALES },
      'GET /vehiculos/v1': { cuerpo: { ...VEHICULO_DUENO, costo: null, moneda_costo: null } },
      'PATCH /vehiculos/v1': { cuerpo: VEHICULO_DUENO },
      'GET /vehiculos/v1/fotos': { cuerpo: [] },
      'GET /vehiculos/v1/precios': { cuerpo: [] },
      'GET /vehiculos/v1/traslados': { cuerpo: [] },
    })
    mostrar('/panel/stock/v1/editar')
    await userEvent.type(await screen.findByLabelText('Costo'), '7.000.000')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await screen.findByText('Cambios guardados')
    expect(await pedidos.find((p) => p.method === 'PATCH')!.json()).toEqual({ costo: '7000000', moneda_costo: 'ARS' })
  })

  it('un error de la API que no es de un campo se muestra arriba', async () => {
    apiFalsa({
      ...conSesion(),
      'GET /sucursales': { cuerpo: SUCURSALES },
      'GET /vehiculos/v1': { cuerpo: VEHICULO_DUENO },
      'PATCH /vehiculos/v1': { status: 409, cuerpo: { detail: 'Un vehículo senado no se puede editar' } },
    })
    mostrar('/panel/stock/v1/editar')
    await userEvent.type(await screen.findByLabelText('Modelo'), ' 5p')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Un vehículo senado no se puede editar')
  })
})
