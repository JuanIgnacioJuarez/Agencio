import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { leerToken } from '../sesion/token'
import { AGENCIA, apiFalsa, DUENO, mostrar } from '../test/utilidades'
import { aSlug } from '../sesion/slug'

it.each([
  ['Autos Maipú S.A.', 'autos-maipu-s-a'],
  ['  Ñandú  Motos!! ', 'nandu-motos'],
])('la dirección de "%s" es %s', (nombre, slug) => {
  expect(aSlug(nombre)).toBe(slug)
})

async function completar() {
  // Hay dos "Nombre": el de la agencia y el de la sucursal.
  await userEvent.type((await screen.findAllByLabelText('Nombre'))[0], 'Autos Maipú')
  await userEvent.type(screen.getByLabelText('Email de la agencia'), 'hola@autos-maipu.com')
  await userEvent.type(screen.getByLabelText('Dirección'), 'San Martín 1234')
  await userEvent.type(screen.getByLabelText('Tu nombre'), 'Nacho')
  await userEvent.type(screen.getByLabelText('Tu email'), 'nacho@autos-maipu.com')
  await userEvent.type(screen.getByLabelText('Contraseña'), 'clave-segura')
  await userEvent.type(screen.getByLabelText('Repetí la contraseña'), 'clave-segura')
}

it('registra la agencia y entra al panel', async () => {
  const { pedidos } = apiFalsa({
    'POST /auth/registro': { status: 201, cuerpo: { access_token: 'nuevo', token_type: 'bearer', debe_cambiar_password: false } },
    'GET /auth/yo': { cuerpo: DUENO },
    'GET /agencia': { cuerpo: AGENCIA },
  })
  mostrar('/registro')
  await completar()
  // El slug se armó solo con el nombre.
  expect(screen.getByLabelText('Dirección del catálogo')).toHaveValue('autos-maipu')
  await userEvent.click(screen.getByRole('button', { name: 'Crear la cuenta' }))

  await screen.findByRole('heading', { name: /Hola, Nacho/ })
  expect(leerToken()).toBe('nuevo')
  expect(await pedidos[0].json()).toEqual({
    agencia_nombre: 'Autos Maipú',
    slug: 'autos-maipu',
    agencia_email: 'hola@autos-maipu.com',
    agencia_telefono: null,
    sucursal_nombre: 'Casa central',
    sucursal_direccion: 'San Martín 1234',
    sucursal_whatsapp: null,
    dueno_nombre: 'Nacho',
    dueno_email: 'nacho@autos-maipu.com',
    dueno_password: 'clave-segura',
  })
})

it('no manda nada si las contraseñas no coinciden', async () => {
  const { espia } = apiFalsa({})
  mostrar('/registro')
  await completar()
  await userEvent.type(screen.getByLabelText('Repetí la contraseña'), 'x')
  await userEvent.click(screen.getByRole('button', { name: 'Crear la cuenta' }))
  expect(await screen.findByText('Las contraseñas no coinciden')).toBeInTheDocument()
  expect(espia).not.toHaveBeenCalled()
})

it('un error de la API sobre un campo aparece debajo de ese campo', async () => {
  apiFalsa({
    'POST /auth/registro': {
      status: 422,
      cuerpo: { detail: [{ loc: ['body', 'slug'], msg: 'Value error, Esa dirección ya la usa otra agencia', type: 'value_error' }] },
    },
  })
  mostrar('/registro')
  await completar()
  await userEvent.click(screen.getByRole('button', { name: 'Crear la cuenta' }))
  expect(await screen.findByText('Esa dirección ya la usa otra agencia')).toBeInTheDocument()
  expect(screen.getByLabelText('Dirección del catálogo')).toHaveAttribute('aria-invalid', 'true')
  expect(screen.queryByRole('alert')).toBeNull()
})
