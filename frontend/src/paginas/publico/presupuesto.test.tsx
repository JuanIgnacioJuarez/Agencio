import { screen, within } from '@testing-library/react'
import { expect, test } from 'vitest'
import { apiFalsa, mostrar, VEHICULO } from '../../test/utilidades'

const TOKEN = 'abcdefghijklmnop1234'
const AGENCIA = { nombre: 'Autos Maipú', slug: 'autos-maipu', logo_url: null, whatsapp: '2615550000' }
const PRESUPUESTO = {
  precio: '8500000.00', moneda: 'ARS', fecha_emision: '2026-12-28', fecha_vencimiento: '2027-01-04',
  observaciones: 'Incluye la transferencia.', cliente_nombre: 'Lucas', vendedor_nombre: 'Ana',
  sucursal_nombre: 'Casa central', sucursal_direccion: 'San Martín 1234', vehiculo: VEHICULO,
  fotos: ['https://fotos/0.webp', 'https://fotos/1.webp'], cotizacion_usd: null, sena: null, pagos: [], saldo: '8500000.00',
}

function abrir(cambios: object = {}, estado = 'vigente') {
  const presupuesto = ['vigente', 'aceptado'].includes(estado) ? { ...PRESUPUESTO, ...cambios } : null
  const api = apiFalsa({ [`GET /publico/presupuestos/${TOKEN}`]: { cuerpo: { estado, agencia: AGENCIA, presupuesto } } })
  mostrar(`/p/${TOKEN}`)
  return api
}

test('el cliente ve el vehículo, el precio, hasta cuándo vale y a quién escribirle', async () => {
  abrir()
  expect(await screen.findByRole('heading', { level: 1, name: 'Volkswagen Gol Trend 2015' })).toBeInTheDocument()
  expect(screen.getByText('Presupuesto para Lucas')).toBeInTheDocument()
  expect(within(screen.getByRole('complementary')).getByText('$ 8.500.000')).toBeInTheDocument()
  expect(screen.getByText('4 ene 2027')).toBeInTheDocument()
  expect(screen.getByText('Incluye la transferencia.')).toBeInTheDocument()
  expect(screen.queryByText('Saldo a pagar')).not.toBeInTheDocument()
  expect(screen.queryByText('Forma de pago')).not.toBeInTheDocument()
  const link = new URL(screen.getByRole('link', { name: 'Consultar por WhatsApp' }).getAttribute('href')!)
  expect(link.pathname).toBe('/5492615550000')
  expect(link.searchParams.get('text')).toContain('presupuesto del Volkswagen Gol Trend 2015')
  // El link lleva el nombre del cliente: fuera de los buscadores.
  expect(document.querySelector('meta[name=robots]')).toHaveAttribute('content', 'noindex')
})

test('con seña y forma de pago muestra cada línea, la cotización y el saldo', async () => {
  abrir({
    sena: { monto: '500.00', moneda: 'USD' }, cotizacion_usd: '1450.00', saldo: '7775000.00',
    pagos: [
      { tipo: 'sena', monto: '500.00', moneda: 'USD', detalle: 'Seña' },
      { tipo: 'permuta', monto: '4000000.00', moneda: 'ARS', detalle: 'Ford Ka 2012' },
      { tipo: 'financiado', monto: '3775000.00', moneda: 'ARS', detalle: '12 cuotas' },
    ],
  })
  expect(await screen.findByText('Saldo a pagar')).toBeInTheDocument()
  expect(screen.getByText('$ 7.775.000')).toBeInTheDocument()
  expect(screen.queryByText('Seña')).not.toBeInTheDocument()
  expect(screen.getByText('Ford Ka 2012')).toBeInTheDocument()
  expect(screen.getByText('Financiación')).toBeInTheDocument()
  expect(screen.getByText('Cotización del dólar: $ 1.450')).toBeInTheDocument()
})

test('aceptado: lo dice, y ya no habla de vencimiento', async () => {
  abrir({}, 'aceptado')
  expect(await screen.findByText('Presupuesto aceptado')).toBeInTheDocument()
  expect(screen.queryByText(/Válido hasta/)).not.toBeInTheDocument()
})

test.each([
  ['vencido', 'Este presupuesto venció', true],
  ['no_disponible', 'Este presupuesto ya no está disponible', true],
  ['pausado', 'Este presupuesto no se puede ver', false],
])('%s: solo el aviso y el contacto', async (estado, titulo, conCatalogo) => {
  abrir({}, estado)
  expect(await screen.findByRole('heading', { name: titulo })).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Escribir por WhatsApp' })).toBeInTheDocument()
  expect(Boolean(screen.queryByRole('link', { name: 'Ver el catálogo' }))).toBe(conCatalogo)
})

test('un link mal copiado', async () => {
  apiFalsa({ 'GET /publico/presupuestos/xx': { status: 404, cuerpo: { detail: 'Presupuesto no encontrado' } } })
  mostrar('/p/xx')
  expect(await screen.findByText('No encontramos este presupuesto')).toBeInTheDocument()
})
