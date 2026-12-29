import { expect, test } from 'vitest'
import { fuentes } from './fotos'

test('una tarjeta nunca baja la original; la principal puede', () => {
  expect(fuentes('https://f/a.webp', 'tarjeta').srcSet).toBe('https://f/a-480.webp 480w, https://f/a-960.webp 960w')
  expect(fuentes('https://f/a.webp', 'principal').srcSet).toContain('https://f/a.webp 1920w')
})

test('lo que no es una foto de la API queda como está', () => {
  expect(fuentes('https://f/logo.png', 'tarjeta')).toEqual({ src: 'https://f/logo.png' })
})
