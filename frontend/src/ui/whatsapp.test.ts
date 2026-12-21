import { describe, expect, it } from 'vitest'
import { numeroWhatsApp } from './whatsapp'

describe('numeroWhatsApp', () => {
  it.each([
    ['261 15-555-0000', '5492615550000'],
    ['0261 15 555 0000', '5492615550000'],
    ['2615550000', '5492615550000'],
    ['11 15 5555-5555', '5491155555555'],
    ['2954 15 55 5555', '5492954555555'],
    ['+54 9 11 5555-5555', '5491155555555'],
    ['+54 261 555 0000', '5492615550000'],
    ['5492615550000', '5492615550000'],
    ['+56 9 8765 4321', '56987654321'],
  ])('%s → %s', (telefono, esperado) => {
    expect(numeroWhatsApp(telefono)).toBe(esperado)
  })

  it.each(['', '4555000', 'llamar a la tarde', null])('sin número completo no hay link: %s', (telefono) => {
    expect(numeroWhatsApp(telefono)).toBeNull()
  })
})
