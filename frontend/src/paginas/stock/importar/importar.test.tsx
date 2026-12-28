import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import { apiFalsa, conSesion, mostrar, SUCURSALES, VENDEDOR } from '../../../test/utilidades'

const DATOS = {
  sucursal_id: 's1', origen: 'compra', tipo_vehiculo: 'auto', marca: 'Volkswagen', modelo: 'Gol Trend', version: null, anio: 2015, kilometraje: 98000,
  combustible: 'nafta', transmision: 'manual', carroceria: 'hatchback', cilindrada: null, color: 'gris', color_detalle: null,
  precio: '8500.00', moneda_precio: 'USD', costo: '7000.00', moneda_costo: 'USD', recibe_permuta: false, patente: 'AB123CD',
}
const GOL = {
  id: 'f1', numero: 2, estado: 'en_revision', original: [{ titulo: 'Vehículo', valor: 'gol trend 1.6' }],
  datos: DATOS, faltan: [] as string[], repetida: null, avisos: [] as string[], lista: true,
}
const sinCombustible = (id: string, modelo: string) => ({
  ...GOL, id, numero: 3, datos: { ...DATOS, marca: 'Ford', modelo, combustible: null }, faltan: ['combustible'], lista: false,
})
const TOTAL = { ...GOL, id: 'f9', numero: 9, estado: 'descartada', avisos: ['No parece un vehículo'], lista: false }
const RESUMEN = { id: 'i1', archivo: 'stock.xlsx', creado_en: '2026-12-24T12:00:00Z', total: 4, pendientes: 0, en_revision: 3, importadas: 0 }
const IMPORTACION = {
  ...RESUMEN, sucursal_id: 's1', columnas: [{ titulo: 'Titular', campo: 'ignorar' }], avisos: [],
  filas: [GOL, sinCombustible('f2', 'Ka'), sinCombustible('f3', 'Focus'), TOTAL],
}
const base = () => ({ ...conSesion(), 'GET /sucursales': { cuerpo: SUCURSALES }, 'GET /importaciones': { cuerpo: [] }, 'GET /importaciones/i1': { cuerpo: IMPORTACION } })

test('sube el archivo y va leyendo de a tandas hasta terminar', async () => {
  let pendientes = 20
  const { pedidos } = apiFalsa({
    ...base(),
    'POST /importaciones': () => ({ status: 201, cuerpo: { ...IMPORTACION, total: 20, pendientes: 20, filas: [] } }),
    'POST /importaciones/i1/interpretar': () => {
      pendientes = Math.max(0, pendientes - 15)
      return { cuerpo: { total: 20, pendientes } }
    },
  })
  const router = mostrar('/panel/stock/importar')
  const usuario = userEvent.setup()
  const archivo = new File(['x'], 'stock.xlsx')
  await usuario.upload(await screen.findByLabelText('Archivo de stock'), archivo)
  await usuario.selectOptions(screen.getByLabelText('Sucursal'), 's2')
  await usuario.click(screen.getByRole('button', { name: 'Leer el archivo' }))
  expect(await screen.findByText('1 vehículo listo para cargar')).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/panel/stock/importar/i1')
  const subida = pedidos.find((p) => p.method === 'POST' && p.url.endsWith('/importaciones'))!
  expect(subida.formulario!.get('sucursal_id')).toBe('s2')
  // 20 filas en tandas de 15: dos pedidos, ni uno más (cada uno se paga).
  expect(pedidos.filter((p) => p.url.endsWith('/interpretar'))).toHaveLength(2)
})

test('si la IA falla dice dónde quedó y deja seguir', async () => {
  let falla = true
  apiFalsa({
    ...base(),
    'GET /importaciones/i1': () => ({ cuerpo: falla ? { ...IMPORTACION, total: 20, pendientes: 5 } : IMPORTACION }),
    'POST /importaciones/i1/interpretar': () => (falla ? { status: 503, cuerpo: { detail: 'El servicio de IA no está disponible' } } : { cuerpo: { total: 20, pendientes: 0 } }),
  })
  mostrar('/panel/stock/importar/i1')
  expect(await screen.findByText('El servicio de IA no está disponible')).toBeInTheDocument()
  expect(screen.getByText('Se leyeron 15 de 20.')).toBeInTheDocument()
  falla = false
  await userEvent.click(screen.getByRole('button', { name: 'Seguir leyendo' }))
  expect(await screen.findByText('1 vehículo listo para cargar')).toBeInTheDocument()
})

test('completa un dato en todas las que les falta, o solo en las marcadas', async () => {
  const cuerpos: unknown[] = []
  apiFalsa({
    ...base(),
    'PATCH /importaciones/i1/filas': async (p) => {
      cuerpos.push(await p.json())
      return { cuerpo: IMPORTACION }
    },
  })
  mostrar('/panel/stock/importar/i1')
  const usuario = userEvent.setup()
  await usuario.selectOptions(await screen.findByLabelText('Completar combustible'), 'diesel')
  await usuario.click(screen.getByRole('button', { name: 'Poner en 2' }))
  await waitFor(() => expect(cuerpos).toEqual([{ ids: ['f2', 'f3'], datos: { combustible: 'diesel' } }]))
  await usuario.click(screen.getByLabelText('Marcar Ford Focus 2015'))
  await usuario.click(await screen.findByRole('button', { name: 'Poner en 1' }))
  await waitFor(() => expect(cuerpos[1]).toEqual({ ids: ['f3'], datos: { combustible: 'diesel' } }))
})

test('carga los listos, en preparación si no se elige otra cosa', async () => {
  const cuerpos: unknown[] = []
  apiFalsa({
    ...base(),
    'POST /importaciones/i1/confirmar': async (p) => {
      cuerpos.push(await p.json())
      return { cuerpo: { cargados: 1, quedan: 2 } }
    },
  })
  mostrar('/panel/stock/importar/i1')
  const usuario = userEvent.setup()
  expect(await screen.findByLabelText('En preparación')).toBeChecked()
  await usuario.click(screen.getByLabelText('Disponibles'))
  expect(screen.getByText(/Se publican ya en tu catálogo/)).toBeInTheDocument()
  await usuario.click(screen.getByRole('button', { name: 'Cargar 1 vehículo' }))
  expect(await screen.findByText('1 vehículo cargado')).toBeInTheDocument()
  expect(cuerpos).toEqual([{ estado: 'disponible' }])
})

test('recupera una fila que quedó afuera', async () => {
  const cuerpos: unknown[] = []
  apiFalsa({
    ...base(),
    'PATCH /importaciones/i1/filas': async (p) => {
      cuerpos.push(await p.json())
      return { cuerpo: IMPORTACION }
    },
  })
  mostrar('/panel/stock/importar/i1')
  await userEvent.click(await screen.findByRole('button', { name: 'Afuera · 1' }))
  expect(screen.getByText(/No parece un vehículo/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /^Recuperar/ }))
  await waitFor(() => expect(cuerpos).toEqual([{ ids: ['f9'], descartar: false }]))
})

test('al editar una fila, lo que falta está vacío y marcado, no supuesto', async () => {
  const cuerpos: { ids: string[]; datos: Record<string, unknown> }[] = []
  apiFalsa({
    ...base(),
    'PATCH /importaciones/i1/filas': async (p) => {
      cuerpos.push(await p.json())
      return { cuerpo: IMPORTACION }
    },
  })
  const router = mostrar('/panel/stock/importar/i1/f2')
  const usuario = userEvent.setup()
  const combustible = await screen.findByLabelText('Combustible')
  expect(combustible).toHaveValue('')
  expect(within(combustible.closest('div')!.parentElement!).getByText('Completalo: no está en la planilla')).toBeInTheDocument()
  await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
  expect(cuerpos).toHaveLength(0)
  await usuario.selectOptions(combustible, 'gnc')
  await usuario.click(screen.getByRole('button', { name: 'Guardar cambios' }))
  await waitFor(() => expect(router.state.location.pathname).toBe('/panel/stock/importar/i1'))
  expect(cuerpos[0].datos).toMatchObject({ combustible: 'gnc', costo: '7000', moneda_costo: 'USD', kilometraje: 98000 })
  expect(cuerpos[0].datos).not.toHaveProperty('descripcion')
})

test('el vendedor no ve el botón de importar', async () => {
  apiFalsa({ ...base(), ...conSesion(VENDEDOR), 'GET /vehiculos': { cuerpo: [] } })
  mostrar('/panel/stock')
  expect(await screen.findByRole('link', { name: '+ Cargar' })).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: /Importar/ })).not.toBeInTheDocument()
})
