import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { apiFalsa, conSesion, mostrar, VENDEDOR } from '../../test/utilidades'

const PRESUPUESTO_CREADO = {
  conversacion_id: 'k1',
  respuesta: 'Listo: presupuesto del Gol Trend para Ana Pérez.\n- Precio: $ 8.500.000\n- Vence en 7 días',
  acciones: [
    { herramienta: 'buscar_vehiculos', ok: true, creado_id: null },
    { herramienta: 'crear_presupuesto', ok: true, creado_id: 'p1' },
  ],
}

describe('asistente', () => {
  it('manda el mensaje, muestra "pensando" y la respuesta con el link a lo que creó', async () => {
    let soltar: () => void = () => {}
    const espera = new Promise<void>((r) => (soltar = r))
    const { pedidos } = apiFalsa({
      ...conSesion(VENDEDOR),
      'POST /asistente': async () => {
        await espera
        return { cuerpo: PRESUPUESTO_CREADO }
      },
    })
    mostrar('/panel/asistente')
    await userEvent.type(await screen.findByLabelText('Mensaje'), 'Presupuesto del Gol para Ana{Enter}')
    expect(screen.getByText('Presupuesto del Gol para Ana')).toBeInTheDocument()
    expect(screen.getByText('Pensando…')).toBeInTheDocument()
    soltar()
    expect(await screen.findByText(/Listo: presupuesto del Gol Trend/)).toBeInTheDocument()
    expect(screen.queryByText('Pensando…')).not.toBeInTheDocument()
    // Solo lo que creó lleva link; lo que buscó, no.
    expect(screen.getAllByRole('link', { name: /Ver el/ })).toHaveLength(1)
    expect(screen.getByRole('link', { name: 'Ver el presupuesto →' })).toHaveAttribute('href', '/panel/presupuestos/p1')
    expect(await pedidos.find((p) => p.method === 'POST')!.json()).toEqual({ mensaje: 'Presupuesto del Gol para Ana', conversacion_id: null })
  })

  it('sigue la misma conversación y la charla nueva arranca de cero', async () => {
    const { pedidos } = apiFalsa({ ...conSesion(), 'POST /asistente': { cuerpo: { ...PRESUPUESTO_CREADO, acciones: [] } } })
    mostrar('/panel/asistente')
    // Las sugerencias arrancan la charla; al dueño le ofrece también las métricas.
    await userEvent.click(await screen.findByRole('button', { name: '¿Cuánto ganamos este mes?' }))
    await screen.findByText(/Listo:/)
    await userEvent.type(screen.getByLabelText('Mensaje'), 'Y otro más{Enter}')
    await screen.findByText('Y otro más')
    const cuerpos = await Promise.all(pedidos.filter((p) => p.method === 'POST').map((p) => p.clone().json()))
    expect(cuerpos.map((c) => c.conversacion_id)).toEqual([null, 'k1'])

    await userEvent.click(screen.getByRole('button', { name: 'Charla nueva' }))
    expect(screen.queryByText('Y otro más')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: '¿Cómo es la financiación?' })).toBeInTheDocument()
  })

  it('si llegó al límite del mes, lo dice y deja el mensaje para reintentar', async () => {
    const LIMITE = 'Este mes ya se usó toda la IA incluida en tu plan. Vuelve a estar disponible el 1 de enero.'
    apiFalsa({ ...conSesion(VENDEDOR), 'POST /asistente': { status: 429, cuerpo: { detail: LIMITE } } })
    mostrar('/panel/asistente')
    await userEvent.type(await screen.findByLabelText('Mensaje'), 'Hola{Enter}')
    expect(await screen.findByRole('alert')).toHaveTextContent(LIMITE)
    expect(screen.getByLabelText('Mensaje')).toHaveValue('Hola')
    expect(screen.queryByRole('button', { name: '¿Cuánto ganamos este mes?' })).not.toBeInTheDocument()
  })
})
