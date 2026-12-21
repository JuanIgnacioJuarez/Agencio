import { describe, expect, it } from 'vitest'
import { centavos, deCentavos, diferencia, type LineaPago } from './datosPresupuesto'

const linea = (monto: string, moneda: 'ARS' | 'USD' = 'ARS'): LineaPago => ({ tipo: 'contado', monto, moneda, detalle: '' })

describe('cuentas en centavos', () => {
  it('ida y vuelta sin perder nada', () => {
    expect(centavos('0.1') + centavos('0.2')).toBe(centavos('0.3'))
    expect(deCentavos(centavos('8500000.5'))).toBe('8500000.50')
    expect(deCentavos(-150n)).toBe('-1.50')
  })

  it('lo que falta para el precio, con montos como se escriben', () => {
    expect(diferencia('8.500.000', 'ARS', [linea('5.000.000'), linea('3000000')])).toBe(centavos('500000'))
    expect(diferencia('8500000', 'ARS', [linea('8500000')])).toBe(0n)
  })

  it('con monedas mezcladas o un monto a medio escribir, no adivina', () => {
    expect(diferencia('18000', 'USD', [linea('1000000')])).toBeNull()
    expect(diferencia('8500000', 'ARS', [linea('abc')])).toBeNull()
  })
})
