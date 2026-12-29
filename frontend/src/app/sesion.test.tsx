import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { guardarToken, leerToken } from '../sesion/token'
import { AGENCIA, apiFalsa, DUENO, mostrar } from '../test/utilidades'

describe('sesión', () => {
  it('sin sesión, el panel lleva al login y después vuelve a donde estaba', async () => {
    apiFalsa({
      'POST /auth/login': { cuerpo: { access_token: 'tok', token_type: 'bearer', debe_cambiar_password: false } },
      'GET /auth/yo': { cuerpo: DUENO },
      'GET /agencia': { cuerpo: AGENCIA },
    })
    const router = mostrar('/panel/clientes')
    await screen.findByRole('heading', { name: 'Ingresar' })
    expect(router.state.location.search).toBe('?volver=%2Fpanel%2Fclientes')

    await userEvent.type(screen.getByLabelText('Email'), 'nacho@autos-maipu.com')
    await userEvent.type(screen.getByLabelText('Contraseña'), 'clave-del-dueno')
    await userEvent.click(screen.getByRole('button', { name: 'Ingresar' }))

    await screen.findByRole('heading', { name: 'Clientes' })
    expect(leerToken()).toBe('tok')
    expect(await screen.findAllByText('Autos Maipú')).not.toHaveLength(0)
  })

  it('un email o contraseña incorrectos se muestran en el formulario', async () => {
    apiFalsa({ 'POST /auth/login': { status: 401, cuerpo: { detail: 'Email o contraseña incorrectos' } } })
    mostrar('/ingresar')
    await userEvent.type(await screen.findByLabelText('Email'), 'x@y.com')
    await userEvent.type(screen.getByLabelText('Contraseña'), 'mala')
    await userEvent.click(screen.getByRole('button', { name: 'Ingresar' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Email o contraseña incorrectos')
    expect(leerToken()).toBeNull()
  })

  it('con la contraseña inicial, primero hay que cambiarla', async () => {
    let debeCambiar = true
    const { pedidos } = apiFalsa({
      'POST /auth/login': { cuerpo: { access_token: 'tok', token_type: 'bearer', debe_cambiar_password: true } },
      'GET /auth/yo': () => ({ cuerpo: { ...DUENO, rol: 'vendedor', debe_cambiar_password: debeCambiar } }),
      'POST /auth/cambiar-password': () => {
        debeCambiar = false
        return { status: 204 }
      },
      'GET /agencia': { cuerpo: AGENCIA },
    })
    mostrar('/ingresar')
    await userEvent.type(await screen.findByLabelText('Email'), 'vendedor@autos-maipu.com')
    await userEvent.type(screen.getByLabelText('Contraseña'), 'clave-inicial')
    await userEvent.click(screen.getByRole('button', { name: 'Ingresar' }))
    await screen.findByText(/Es tu primer ingreso/)

    await userEvent.type(screen.getByLabelText('Contraseña actual'), 'clave-inicial')
    await userEvent.type(screen.getByLabelText('Contraseña nueva'), 'corta')
    await userEvent.type(screen.getByLabelText('Repetí la contraseña nueva'), 'corta')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('al menos 8 caracteres')
    expect(pedidos.some((p) => p.url.endsWith('/auth/cambiar-password'))).toBe(false)

    await userEvent.clear(screen.getByLabelText('Contraseña nueva'))
    await userEvent.clear(screen.getByLabelText('Repetí la contraseña nueva'))
    await userEvent.type(screen.getByLabelText('Contraseña nueva'), 'clave-propia')
    await userEvent.type(screen.getByLabelText('Repetí la contraseña nueva'), 'clave-propia')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))
    await screen.findByRole('heading', { name: /Hola, Nacho/ })
  })

  it('el panel no se puede usar sin cambiar la contraseña inicial', async () => {
    guardarToken('tok')
    apiFalsa({ 'GET /auth/yo': { cuerpo: { ...DUENO, debe_cambiar_password: true } } })
    mostrar('/panel/stock')
    await screen.findByRole('heading', { name: 'Cambiar contraseña' })
  })

  it('si la sesión vence, vuelve al login sin el token', async () => {
    guardarToken('vencido')
    apiFalsa({
      'GET /auth/yo': { status: 401, cuerpo: { detail: 'Sesión inválida o vencida' } },
      'GET /agencia': { status: 401, cuerpo: { detail: 'Sesión inválida o vencida' } },
    })
    mostrar('/panel')
    await screen.findByRole('heading', { name: 'Ingresar' })
    expect(leerToken()).toBeNull()
  })

  it('salir borra la sesión', async () => {
    guardarToken('tok')
    apiFalsa({ 'GET /auth/yo': { cuerpo: DUENO }, 'GET /agencia': { cuerpo: AGENCIA } })
    mostrar('/panel')
    await screen.findByRole('heading', { name: /Hola, Nacho/ })
    await userEvent.click(screen.getAllByRole('button', { name: 'Salir' })[0])
    await screen.findByRole('heading', { name: 'Ingresar' })
    expect(leerToken()).toBeNull()
  })
})

describe('rutas', () => {
  it('una dirección que no existe muestra el aviso', async () => {
    guardarToken('tok')
    apiFalsa({ 'GET /auth/yo': { cuerpo: DUENO }, 'GET /agencia': { cuerpo: AGENCIA } })
    mostrar('/panel/no-existe')
    await screen.findByRole('heading', { name: 'Página no encontrada' })
  })

  it('/ lleva al panel', async () => {
    guardarToken('tok')
    apiFalsa({ 'GET /auth/yo': { cuerpo: DUENO }, 'GET /agencia': { cuerpo: AGENCIA } })
    const router = mostrar('/')
    await waitFor(() => expect(router.state.location.pathname).toBe('/panel'))
  })
})
