import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { apiFalsa, conSesion, mostrar, SUCURSALES, VEHICULO, VEHICULO_DUENO, VENDEDOR } from '../../test/utilidades'

const foto = (n: number, portada = false) => ({
  id: `f${n}`,
  url: `https://fotos.test/f${n}.webp`,
  orden: n - 1,
  es_portada: portada,
  ancho: 1600,
  alto: 1200,
})

/** Lo que pide la ficha además del vehículo. */
function ficha(vehiculo: object, fotos: object[] = []) {
  return {
    ...conSesion(),
    'GET /sucursales': { cuerpo: SUCURSALES },
    'GET /vehiculos/v1': { cuerpo: vehiculo },
    'GET /vehiculos/v1/fotos': { cuerpo: fotos },
    'GET /vehiculos/v1/precios': { cuerpo: [] },
    'GET /vehiculos/v1/traslados': { cuerpo: [] },
  }
}

const archivo = (nombre: string) => new File(['x'], nombre, { type: 'image/jpeg' })

describe('fotos', () => {
  it('sube varias de a una y si falla una, sigue con las demás', async () => {
    let n = 0
    const { pedidos } = apiFalsa({
      ...ficha(VEHICULO_DUENO),
      'POST /vehiculos/v1/fotos': (p) => {
        n += 1
        const nombre = (p.formulario!.get('archivo') as File).name
        return nombre === 'rota.jpg'
          ? { status: 422, cuerpo: { detail: 'El archivo no es una imagen válida' } }
          : { status: 201, cuerpo: foto(n, n === 1) }
      },
    })
    mostrar('/panel/stock/v1')
    await screen.findByRole('button', { name: 'Subir fotos' })
    await userEvent.upload(screen.getByLabelText('Elegir fotos'), [archivo('frente.jpg'), archivo('rota.jpg'), archivo('lado.jpg')])

    expect(await screen.findByText('2 fotos subidas')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('rota.jpg: El archivo no es una imagen válida')
    expect(pedidos.filter((p) => p.method === 'POST')).toHaveLength(3)
  })

  it('no deja pasar de 20 fotos', async () => {
    const diecinueve = Array.from({ length: 19 }, (_, i) => foto(i + 1, i === 0))
    const { pedidos } = apiFalsa({ ...ficha(VEHICULO_DUENO, diecinueve), 'POST /vehiculos/v1/fotos': { status: 201, cuerpo: foto(20) } })
    mostrar('/panel/stock/v1')
    await userEvent.upload(await screen.findByLabelText('Elegir fotos'), [archivo('a.jpg'), archivo('b.jpg'), archivo('c.jpg')])
    expect(await screen.findByText(/hasta 20 fotos: 2 no se subieron/)).toBeInTheDocument()
    expect(pedidos.filter((p) => p.method === 'POST')).toHaveLength(1)
  })

  it('ordena con flechas, elige la portada y borra con confirmación', async () => {
    const fotos = [foto(1, true), foto(2), foto(3)]
    const { pedidos } = apiFalsa({
      ...ficha(VEHICULO_DUENO, fotos),
      'PUT /vehiculos/v1/fotos/orden': { cuerpo: [foto(2), foto(1, true), foto(3)] },
      'PUT /vehiculos/v1/fotos/f3/portada': { cuerpo: [foto(1), foto(2), foto(3, true)] },
      'DELETE /vehiculos/v1/fotos/f2': { status: 204 },
    })
    mostrar('/panel/stock/v1')
    await userEvent.click(await screen.findByRole('button', { name: 'Ordenar o borrar' }))

    await userEvent.click(screen.getByRole('button', { name: 'Mover la foto 1 después' }))
    await screen.findByRole('button', { name: 'Usar la foto 1 de portada' }) // la foto 2 pasó adelante
    expect(await pedidos.find((p) => p.method === 'PUT')!.json()).toEqual({ ids: ['f2', 'f1', 'f3'] })

    await userEvent.click(screen.getByRole('button', { name: 'Usar la foto 3 de portada' }))
    await screen.findByRole('button', { name: 'Usar la foto 1 de portada' })
    expect(pedidos.some((p) => p.url.endsWith('/fotos/f3/portada'))).toBe(true)

    await userEvent.click(screen.getByRole('button', { name: 'Borrar la foto 2' }))
    expect(pedidos.some((p) => p.method === 'DELETE')).toBe(false)
    await userEvent.click(screen.getByRole('button', { name: 'Sí' }))
    await screen.findByRole('button', { name: 'Borrar la foto 2' }) // se recargan
    expect(pedidos.some((p) => p.method === 'DELETE' && p.url.endsWith('/fotos/f2'))).toBe(true)
  })

  it('un vehículo vendido muestra las fotos pero no deja cambiarlas', async () => {
    apiFalsa({ ...ficha({ ...VEHICULO_DUENO, estado: 'vendido' }, [foto(1, true)]), 'GET /ventas': { cuerpo: [] } })
    mostrar('/panel/stock/v1')
    expect(await screen.findByAltText('Foto de portada')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /fotos/i })).toBeNull()
    expect(screen.queryByRole('button', { name: /Escribir con IA/ })).toBeNull()
  })
})

describe('descripción con IA', () => {
  it('trae un borrador, se corrige y se guarda', async () => {
    const { pedidos } = apiFalsa({
      ...ficha(VEHICULO),
      ...conSesion(VENDEDOR),
      'POST /vehiculos/v1/descripcion': { cuerpo: { descripcion: 'Gol Trend impecable, único dueño.' } },
      'PATCH /vehiculos/v1': { cuerpo: { ...VEHICULO, descripcion: 'Gol Trend impecable, único dueño. Service al día.' } },
    })
    mostrar('/panel/stock/v1')
    await userEvent.click(await screen.findByRole('button', { name: 'Escribir con IA' }))
    const texto = await screen.findByLabelText('Revisalo antes de guardar')
    expect(texto).toHaveValue('Gol Trend impecable, único dueño.')
    await userEvent.type(texto, ' Service al día.')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByText('Descripción guardada')).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'PATCH')!.json()).toEqual({
      descripcion: 'Gol Trend impecable, único dueño. Service al día.',
    })
  })

  it('si se llegó al límite de gasto, lo dice', async () => {
    apiFalsa({
      ...ficha(VEHICULO_DUENO),
      'POST /vehiculos/v1/descripcion': { status: 429, cuerpo: { detail: 'La agencia llegó al límite de gasto de IA del mes' } },
    })
    mostrar('/panel/stock/v1')
    await userEvent.click(await screen.findByRole('button', { name: 'Escribir con IA' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('límite de gasto de IA')
  })
})

describe('carga rápida', () => {
  it('completa el formulario con lo que dijo y marca lo que falta', async () => {
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /sucursales': { cuerpo: SUCURSALES },
      'POST /vehiculos/carga-rapida': {
        cuerpo: {
          vehiculo: {
            sucursal_id: null,
            origen: null,
            tipo_vehiculo: 'auto',
            marca: 'Volkswagen',
            modelo: 'Gol Trend',
            version: null,
            anio: 2015,
            kilometraje: 98000,
            combustible: 'nafta',
            transmision: null,
            carroceria: null,
            cilindrada: null,
            color: 'gris',
            color_detalle: null,
            precio: '8500000',
            moneda_precio: 'ARS',
            recibe_permuta: true,
            patente: null,
          },
          faltantes: ['origen', 'transmision', 'carroceria'],
          advertencias: [],
          otros_datos: ['único dueño'],
        },
      },
    })
    mostrar('/panel/stock/nuevo')
    await userEvent.type(await screen.findByLabelText('El vehículo, en tus palabras'), 'gol trend 2015 gris 98 mil km 8.5 palos toma permuta')
    await userEvent.click(screen.getByRole('button', { name: 'Completar el formulario' }))

    expect(await screen.findByText('Listo. Falta completar: origen, transmisión, carrocería.')).toBeInTheDocument()
    expect(screen.getByText(/También dijiste: único dueño/)).toBeInTheDocument()
    expect(screen.getByLabelText('Marca')).toHaveValue('Volkswagen')
    expect(screen.getByLabelText('Kilómetros')).toHaveValue('98000')
    expect(screen.getByLabelText('Precio de venta')).toHaveValue('8500000')
    expect(screen.getByLabelText('Toma permuta')).toBeChecked()
    expect(screen.getByLabelText('Carrocería')).toHaveAttribute('aria-invalid', 'true')
    // Al completarlo, deja de estar marcado.
    await userEvent.selectOptions(screen.getByLabelText('Carrocería'), 'Hatchback')
    expect(screen.getByLabelText('Carrocería')).not.toHaveAttribute('aria-invalid')
    expect(JSON.parse(await pedidos.find((p) => p.method === 'POST')!.text())).toEqual({
      texto: 'gol trend 2015 gris 98 mil km 8.5 palos toma permuta',
    })
    expect(within(screen.getByRole('main')).queryByRole('alert')).toBeNull()
  })
})
