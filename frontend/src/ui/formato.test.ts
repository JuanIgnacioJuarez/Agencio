import { describe, expect, it } from 'vitest'
import { etiqueta, fecha, km, leerMonto, montoParaEditar, plata } from './formato'

describe('plata', () => {
  it.each([
    ['18500.00', 'USD', 'USD 18.500'],
    ['25000000.00', 'ARS', '$ 25.000.000'],
    ['1234.5', 'ARS', '$ 1.234,50'],
    ['0.00', 'USD', 'USD 0'],
    ['999', 'ARS', '$ 999'],
  ] as const)('%s %s → %s', (monto, moneda, texto) => {
    expect(plata(monto, moneda)).toBe(texto)
  })
})

describe('leerMonto', () => {
  it.each([
    ['18500', '18500'],
    ['18.500', '18500'],
    ['8.000.000', '8000000'],
    ['18.500,50', '18500.50'],
    ['18500,5', '18500.5'],
    ['USD 18.500', '18500'],
    ['$ 1.000', '1000'],
    ['12.5', '12.5'],
    ['', null],
    ['abc', null],
    ['-5', null],
    ['1,234,5', null],
  ])('"%s" → %s', (texto, monto) => {
    expect(leerMonto(texto)).toBe(monto)
  })

  it('lo que se muestra para editar se vuelve a leer igual', () => {
    expect(leerMonto(montoParaEditar('18500.00'))).toBe('18500')
    expect(leerMonto(montoParaEditar('1234.50'))).toBe('1234.50')
  })
})

it('kilómetros y etiquetas', () => {
  expect(km(98000)).toBe('98.000 km')
  expect(etiqueta('en_preparacion')).toBe('En preparación')
  expect(etiqueta('nafta')).toBe('Nafta')
  expect(etiqueta('gnc')).toBe('GNC')
})

describe('fecha', () => {
  it('una fecha sola es ese día, sin correrse por la zona horaria', () => {
    expect(fecha('2026-12-01')).toBe('1 dic 2026')
  })
})
