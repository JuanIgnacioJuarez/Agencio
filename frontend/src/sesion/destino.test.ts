import { expect, it } from 'vitest'
import { destinoSeguro } from './destino'

it.each([
  ['/panel/stock?estado=disponible', '/panel/stock?estado=disponible'],
  [null, '/panel'],
  ['https://sitio-falso.com', '/panel'],
  ['//sitio-falso.com', '/panel'],
  ['/\\sitio-falso.com', '/panel'],
])('volver=%s va a %s', (volver, destino) => {
  expect(destinoSeguro(volver)).toBe(destino)
})
