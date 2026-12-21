import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { apiFalsa, conSesion, mostrar, VENDEDOR } from '../../test/utilidades'
import { ancho, dias, montos, nombreMes } from './datosMetricas'

const METRICAS = {
  fecha_desde: '2026-12-01',
  fecha_hasta: '2026-12-21',
  vendidos: 3,
  ganancia: [
    { moneda: 'ARS', monto: '1500000.00' },
    { moneda: 'USD', monto: '2000.00' },
  ],
  sin_ganancia: 1,
  dias_hasta_vender: '24.4',
  por_mes: [{ mes: '2026-12', vendidos: 3, ganancia: [{ moneda: 'ARS', monto: '1500000.00' }], sin_ganancia: 1 }],
  por_vendedor: [
    { usuario_id: 'u2', nombre: 'Lucía', vendidos: 2, facturado: [{ moneda: 'USD', monto: '30000.00' }], ganancia: [{ moneda: 'USD', monto: '2000.00' }], sin_ganancia: 0 },
  ],
  stock: { vehiculos: 12, dias_promedio: '40', capital_invertido: [{ moneda: 'ARS', monto: '90000000.00' }], sin_costo: 2 },
  deuda_consignantes: { total: [{ moneda: 'USD', monto: '13500.00' }], consignaciones: 1, sin_calcular: 0 },
}

describe('cuentas', () => {
  it('nunca suma monedas distintas y redondea los días', () => {
    expect(montos(METRICAS.ganancia as never)).toBe('$ 1.500.000 + USD 2.000')
    expect(montos([])).toBe('—')
    expect(nombreMes('2026-01')).toBe('ene 2026')
    expect(dias('24.4')).toBe('24 días')
    expect(dias(null)).toBe('—')
    expect(ancho(1, 50)).toBe(4) // una barra con algo se ve
    expect(ancho(0, 50)).toBe(0)
  })
})

describe('métricas', () => {
  it('muestra ganancia por moneda, por vendedor y lo que queda corto, y cambia de período', async () => {
    const { pedidos } = apiFalsa({ ...conSesion(), 'GET /metricas': { cuerpo: METRICAS } })
    mostrar('/panel/metricas')
    expect(await screen.findByText('$ 1.500.000 + USD 2.000')).toBeInTheDocument()
    expect(screen.getAllByText('1 venta sin ganancia calculada').length).toBeGreaterThan(0)
    expect(screen.getByText('Lucía')).toBeInTheDocument()
    expect(screen.getByText('2 sin costo cargado: el capital queda corto')).toBeInTheDocument()
    expect(screen.getByText('USD 13.500')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Este año' }))
    const ultimo = new URL(pedidos.filter((p) => p.url.includes('/metricas')).at(-1)!.url)
    expect(ultimo.searchParams.get('fecha_desde')).toBe(`${new Date().getFullYear()}-01-01`)
  })
})

describe('inicio', () => {
  it('al dueño, cómo va el mes y sus avisos', async () => {
    apiFalsa({
      ...conSesion(),
      'GET /metricas': { cuerpo: METRICAS },
      'GET /notificaciones': {
        cuerpo: [{ id: 'n1', tipo: 'cambio_precio', vehiculo_id: 'v1', mensaje: 'Lucía bajó el precio del Gol', leida: false, creado_en: '2026-12-20T12:00:00Z' }],
      },
    })
    mostrar('/panel')
    expect(await screen.findByText('Este mes')).toBeInTheDocument()
    expect(await screen.findByText('12')).toBeInTheDocument()
    expect(await screen.findByText('Lucía bajó el precio del Gol')).toBeInTheDocument()
  })

  it('al vendedor, accesos rápidos y nada de plata', async () => {
    const { pedidos } = apiFalsa({ ...conSesion(VENDEDOR), 'GET /notificaciones': { cuerpo: [] } })
    mostrar('/panel')
    expect(await screen.findByRole('link', { name: /Cargar un vehículo/ })).toHaveAttribute('href', '/panel/stock/nuevo')
    expect(screen.getByRole('link', { name: /Armar un presupuesto/ })).toBeInTheDocument()
    expect(screen.queryByText('Este mes')).not.toBeInTheDocument()
    expect(pedidos.some((p) => p.url.includes('/metricas'))).toBe(false)
  })
})
