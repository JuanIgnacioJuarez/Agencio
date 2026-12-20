import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { AGENCIA, apiFalsa, conSesion, DUENO, mostrar, SUCURSALES, VENDEDOR } from '../../test/utilidades'

describe('lo que ve el vendedor', () => {
  it('en "Más" no aparecen las secciones del dueño', async () => {
    apiFalsa(conSesion(VENDEDOR))
    mostrar('/panel/mas')
    await screen.findByRole('heading', { name: 'Más' })
    const principal = screen.getByRole('main')
    expect(within(principal).getByRole('link', { name: /Ventas y señas/ })).toBeInTheDocument()
    for (const nombre of ['Equipo', 'Sucursales', 'Datos y logo', 'Métricas', 'Consignaciones', 'Uso de IA']) {
      expect(within(principal).queryByRole('link', { name: new RegExp(nombre) })).toBeNull()
    }
  })

  it('si entra a una pantalla del dueño, no se pide nada a la API', async () => {
    const { pedidos } = apiFalsa(conSesion(VENDEDOR))
    mostrar('/panel/equipo')
    await screen.findByRole('heading', { name: 'Solo para el dueño' })
    expect(pedidos.map((p) => new URL(p.url).pathname)).not.toContain('/usuarios')
  })
})

describe('datos y logo', () => {
  it('guarda los datos y un campo vacío va como null', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'PATCH /agencia': (pedido) => ({ cuerpo: { ...AGENCIA, nombre: 'Autos Maipú Motors', _pedido: pedido.url } }),
    })
    mostrar('/panel/agencia')
    const nombre = await screen.findByLabelText('Nombre')
    expect(screen.getByRole('button', { name: 'Guardar' })).toBeDisabled()
    await userEvent.type(nombre, ' Motors')
    await userEvent.type(screen.getByLabelText('WhatsApp'), '2615551234')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByText('Datos guardados')).toBeInTheDocument()
    const patch = pedidos.find((p) => p.method === 'PATCH')!
    expect(await patch.json()).toEqual({
      nombre: 'Autos Maipú Motors',
      email: 'hola@autos-maipu.com',
      telefono: null,
      whatsapp: '2615551234',
    })
  })

  it('sube el logo como archivo', async () => {
    const { pedidos } = apiFalsa({ ...conSesion(), 'PUT /agencia/logo': { cuerpo: { ...AGENCIA, logo_url: 'http://x/logo.png' } } })
    mostrar('/panel/agencia')
    await screen.findByRole('button', { name: 'Subir logo' })
    const logo = new File(['png'], 'logo.png', { type: 'image/png' })
    await userEvent.upload(screen.getByLabelText('Archivo del logo'), logo)
    expect(await screen.findByText('Logo actualizado')).toBeInTheDocument()
    const cuerpo = pedidos.find((p) => p.method === 'PUT')!.formulario!
    expect((cuerpo.get('archivo') as File).name).toBe('logo.png')
  })
})

describe('sucursales', () => {
  it('crea una sucursal nueva', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /sucursales': { cuerpo: SUCURSALES },
      'POST /sucursales': { status: 201, cuerpo: { id: 's3', nombre: 'Luján', direccion: 'Ruta 7', telefono: null, whatsapp: null } },
    })
    mostrar('/panel/sucursales')
    await screen.findByText('Godoy Cruz')
    await userEvent.click(screen.getByRole('button', { name: 'Nueva sucursal' }))
    await userEvent.type(screen.getByLabelText('Nombre'), 'Luján')
    await userEvent.type(screen.getByLabelText('Dirección'), 'Ruta 7')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByText('Sucursal creada')).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'POST')!.json()).toEqual({
      nombre: 'Luján',
      direccion: 'Ruta 7',
      telefono: null,
      whatsapp: null,
    })
  })

  it('edita una sucursal', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /sucursales': { cuerpo: SUCURSALES },
      'PATCH /sucursales/s2': { cuerpo: { ...SUCURSALES[1], direccion: 'Perú 52' } },
    })
    mostrar('/panel/sucursales')
    await userEvent.click(await screen.findByRole('button', { name: 'Editar Godoy Cruz' }))
    const direccion = screen.getByLabelText('Dirección')
    await userEvent.clear(direccion)
    await userEvent.type(direccion, 'Perú 52')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByText('Sucursal guardada')).toBeInTheDocument()
    expect((await pedidos.find((p) => p.method === 'PATCH')!.json()).direccion).toBe('Perú 52')
  })
})

describe('equipo', () => {
  const equipo = [DUENO, { ...VENDEDOR, sucursal_id: 's2', debe_cambiar_password: true }]

  it('lista los vendedores (no al dueño) con su sucursal', async () => {
    apiFalsa({ ...conSesion(), 'GET /usuarios': { cuerpo: equipo }, 'GET /sucursales': { cuerpo: SUCURSALES } })
    mostrar('/panel/equipo')
    expect(await screen.findByText('Lucía')).toBeInTheDocument()
    expect(screen.getByText(/Godoy Cruz · Todavía no entró/)).toBeInTheDocument()
    expect(within(screen.getByRole('main')).queryByText('Nacho')).toBeNull()
  })

  it('suma un vendedor y muestra la contraseña inicial para pasársela', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /usuarios': { cuerpo: [DUENO] },
      'GET /sucursales': { cuerpo: SUCURSALES },
      'POST /usuarios': (pedido) => ({ status: 201, cuerpo: { ...VENDEDOR, id: 'u3', nombre: 'Pedro', email: 'pedro@x.com', _url: pedido.url } }),
    })
    mostrar('/panel/equipo')
    await screen.findByText('Todavía no sumaste vendedores.')
    await userEvent.click(screen.getByRole('button', { name: 'Sumar vendedor' }))
    await userEvent.type(screen.getByLabelText('Nombre'), 'Pedro')
    await userEvent.type(screen.getByLabelText('Email'), 'pedro@x.com')
    await userEvent.selectOptions(screen.getByLabelText('Sucursal'), 'Godoy Cruz')
    const password = (screen.getByLabelText('Contraseña inicial') as HTMLInputElement).value
    expect(password).toMatch(/^[a-zA-Z2-9]{10}$/)
    await userEvent.click(screen.getByRole('button', { name: 'Sumar' }))

    expect(await screen.findByText(/Pedro ya está en el equipo/)).toBeInTheDocument()
    expect(screen.getByText(password)).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'POST')!.json()).toEqual({
      nombre: 'Pedro',
      email: 'pedro@x.com',
      sucursal_id: 's2',
      password_inicial: password,
    })
  })

  it('desactivar pide confirmación', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /usuarios': { cuerpo: equipo },
      'GET /sucursales': { cuerpo: SUCURSALES },
      'PATCH /usuarios/u2': { cuerpo: { ...VENDEDOR, activo: false } },
    })
    mostrar('/panel/equipo')
    await userEvent.click(await screen.findByRole('button', { name: 'Editar Lucía' }))
    await userEvent.click(screen.getByRole('button', { name: 'Desactivar' }))
    expect(pedidos.some((p) => p.method === 'PATCH')).toBe(false)
    await userEvent.click(screen.getByRole('button', { name: 'Sí, desactivar' }))
    expect(await screen.findByText('Vendedor desactivado')).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'PATCH')!.json()).toEqual({ activo: false })
  })
})
