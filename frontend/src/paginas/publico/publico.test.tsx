import { act, fireEvent, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'
import { apiFalsa, mostrar } from '../../test/utilidades'
import { CADA_MS } from './Destacados'

const BASE = 'GET /publico/agencias/autos-maipu'
const AGENCIA = { nombre: 'Autos Maipú', slug: 'autos-maipu', whatsapp: '2615550000', logo_url: null, pausada: false, marcas: ['Ford', 'Volkswagen'] }
const GOL = {
  id: 'v1', tipo_vehiculo: 'auto', marca: 'Volkswagen', modelo: 'Gol Trend', version: 'Highline 1.6', anio: 2015, kilometraje: 98000,
  combustible: 'nafta', transmision: 'manual', carroceria: 'hatchback', cilindrada: null, color: 'gris', color_detalle: null,
  precio: '8500000.00', moneda_precio: 'ARS', sucursal_nombre: 'Casa central', portada_url: 'https://fotos/gol-0.webp',
}
const RANGER = { ...GOL, id: 'v2', marca: 'Ford', modelo: 'Ranger', version: 'XLT', anio: 2020, precio: '30000.00', moneda_precio: 'USD', portada_url: 'https://fotos/ranger-0.webp' }
const SIN_FOTO = { ...GOL, id: 'v3', marca: 'Ford', modelo: 'Ka', portada_url: null }
const detalle = (v: typeof GOL, cuantas: number) => ({
  ...v,
  descripcion: 'Único dueño.\nService al día.',
  sucursal_direccion: 'San Martín 1234',
  whatsapp: '2615550000',
  fotos: Array.from({ length: cuantas }, (_, i) => `https://fotos/${v.modelo}-${i}.webp`),
})

function api(cambios: object = {}) {
  return apiFalsa({
    [BASE]: { cuerpo: AGENCIA },
    [`${BASE}/vehiculos`]: { cuerpo: { total: 3, vehiculos: [GOL, RANGER, SIN_FOTO] } },
    [`${BASE}/vehiculos/v1`]: { cuerpo: detalle(GOL, 7) },
    [`${BASE}/vehiculos/v2`]: { cuerpo: detalle(RANGER as typeof GOL, 2) },
    ...cambios,
  })
}

afterEach(() => vi.useRealTimers())

test('el catálogo muestra el collage y la grilla, sin sesión', async () => {
  api()
  mostrar('/autos-maipu')
  const destacados = await screen.findByRole('region', { name: 'Últimos ingresos' })
  expect(within(destacados).getByText('Volkswagen Gol Trend 2015')).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: '3 vehículos' })).toBeInTheDocument()
  expect(screen.getByRole('link', { name: /Ford Ka 2015/ })).toHaveAttribute('href', '/autos-maipu/v3')
  expect(screen.getAllByText('USD 30.000').length).toBeGreaterThan(0)
})

test('el collage pasa solo, saltea los que no tienen foto y se puede pausar', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  api()
  mostrar('/autos-maipu')
  const destacados = await screen.findByRole('region', { name: 'Últimos ingresos' })
  act(() => vi.advanceTimersByTime(CADA_MS))
  expect(within(destacados).getByText('Ford Ranger 2020')).toBeInTheDocument()
  // El Ka no tiene foto: vuelve al primero.
  act(() => vi.advanceTimersByTime(CADA_MS))
  expect(within(destacados).getByText('Volkswagen Gol Trend 2015')).toBeInTheDocument()
  fireEvent.click(within(destacados).getByRole('button', { name: 'Pausar' }))
  act(() => vi.advanceTimersByTime(CADA_MS * 3))
  expect(within(destacados).getByText('Volkswagen Gol Trend 2015')).toBeInTheDocument()
  fireEvent.click(within(destacados).getByRole('button', { name: 'Siguiente' }))
  expect(within(destacados).getByText('Ford Ranger 2020')).toBeInTheDocument()
})

test('los filtros van a la URL y esconden el collage; el precio lleva su moneda', async () => {
  api()
  const router = mostrar('/autos-maipu')
  const usuario = userEvent.setup()
  await screen.findByRole('region', { name: 'Últimos ingresos' })
  await usuario.selectOptions(screen.getByLabelText('Marca'), 'Ford')
  expect(router.state.location.search).toBe('?marca=Ford')
  expect(screen.queryByRole('region', { name: 'Últimos ingresos' })).not.toBeInTheDocument()
  await usuario.click(screen.getByRole('button', { name: 'Precio y más' }))
  await usuario.type(screen.getByLabelText('Precio hasta'), '35.000')
  await usuario.click(screen.getByRole('button', { name: 'Aplicar' }))
  const params = new URLSearchParams(router.state.location.search)
  expect(Object.fromEntries(params)).toEqual({ marca: 'Ford', precio_max: '35000', moneda: 'USD' })
  await usuario.click(screen.getByRole('button', { name: 'Limpiar' }))
  expect(router.state.location.search).toBe('')
})

test('la ficha ordena los datos y abre WhatsApp nombrando el vehículo', async () => {
  api()
  mostrar('/autos-maipu/v1')
  expect(await screen.findByRole('heading', { level: 1, name: 'Volkswagen Gol Trend 2015' })).toBeInTheDocument()
  expect(screen.getByText('Kilometraje').nextSibling).toHaveTextContent('98.000 km')
  expect(screen.queryByText('Cilindrada')).not.toBeInTheDocument()
  const link = new URL(screen.getByRole('link', { name: 'Consultar por WhatsApp' }).getAttribute('href')!)
  expect(link.pathname).toBe('/5492615550000')
  expect(link.searchParams.get('text')).toContain('Volkswagen Gol Trend 2015')
  expect(link.searchParams.get('text')).toContain('/autos-maipu/v1')
  // 7 fotos: 5 en el collage y el resto contado.
  expect(screen.getByText('+2')).toBeInTheDocument()
})

test('tocar una foto abre la galería en esa foto', async () => {
  api()
  mostrar('/autos-maipu/v1')
  const usuario = userEvent.setup()
  await usuario.click(await screen.findByRole('button', { name: 'Ver la foto 3' }))
  expect(screen.getByText('3 de 7')).toBeInTheDocument()
  await usuario.click(screen.getByText('Siguiente →'))
  expect(screen.getByText('4 de 7')).toBeInTheDocument()
  await usuario.click(screen.getByText('Cerrar'))
  expect(screen.queryByText('4 de 7')).not.toBeInTheDocument()
})

test('un vehículo que ya no está invita a ver el catálogo', async () => {
  api({ [`${BASE}/vehiculos/v9`]: { status: 404, cuerpo: { detail: 'Vehículo no encontrado' } } })
  mostrar('/autos-maipu/v9')
  expect(await screen.findByText('Este vehículo ya no está disponible')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Ver el catálogo' })).toHaveAttribute('href', '/autos-maipu')
})

test('una agencia pausada muestra el aviso y su WhatsApp, sin pedir vehículos', async () => {
  const { pedidos } = api({ [BASE]: { cuerpo: { ...AGENCIA, pausada: true, marcas: [] } } })
  mostrar('/autos-maipu')
  expect(await screen.findByText('Catálogo en pausa')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Escribir por WhatsApp' })).toBeInTheDocument()
  expect(pedidos).toHaveLength(1)
})

test('una agencia que no existe', async () => {
  api({ [BASE]: { status: 404, cuerpo: { detail: 'Agencia no encontrada' } } })
  mostrar('/autos-maipu')
  expect(await screen.findByText('No encontramos esta agencia')).toBeInTheDocument()
})
