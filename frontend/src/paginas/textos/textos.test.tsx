import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { apiFalsa, conSesion, mostrar, VENDEDOR } from '../../test/utilidades'

const FINANCIACION = {
  id: 't1',
  titulo: 'Financiación',
  contenido: 'Financiamos hasta el 50 % en 12 cuotas fijas.',
  actualizado_en: '2026-12-10T12:00:00Z',
}

describe('textos', () => {
  it('el vendedor los busca y los copia, pero no los edita', async () => {
    const escribir = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText: escribir }, configurable: true })
    const { pedidos } = apiFalsa({ ...conSesion(VENDEDOR), 'GET /textos': { cuerpo: [FINANCIACION] } })
    mostrar('/panel/textos')
    const tarjeta = within((await screen.findByRole('heading', { name: 'Financiación' })).closest('article')!)
    expect(screen.queryByRole('button', { name: '+ Texto' })).not.toBeInTheDocument()
    expect(tarjeta.queryByRole('button', { name: 'Editar' })).not.toBeInTheDocument()
    await userEvent.click(tarjeta.getByRole('button', { name: 'Copiar' }))
    expect(escribir).toHaveBeenCalledWith(FINANCIACION.contenido)
    expect(await screen.findByText('Texto copiado')).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Buscar en los textos'), 'cuotas')
    await vi.waitFor(() => expect(pedidos.some((p) => new URL(p.url).searchParams.get('buscar') === 'cuotas')).toBe(true))
  })

  it('el dueño arranca por los que más se preguntan y edita', async () => {
    let lista: object[] = []
    const { pedidos } = apiFalsa({
      ...conSesion(),
      'GET /textos': () => ({ cuerpo: lista }),
      'POST /textos': () => {
        lista = [FINANCIACION]
        return { status: 201, cuerpo: FINANCIACION }
      },
      'PATCH /textos/t1': { cuerpo: { ...FINANCIACION, contenido: 'Hasta 18 cuotas.' } },
    })
    mostrar('/panel/textos')
    await userEvent.click(await screen.findByRole('button', { name: 'Financiación' }))
    expect(screen.getByLabelText('Título')).toHaveValue('Financiación')
    await userEvent.type(screen.getByLabelText('Texto'), FINANCIACION.contenido)
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByText('Texto creado')).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'POST')!.json()).toEqual({ titulo: 'Financiación', contenido: FINANCIACION.contenido })

    await userEvent.click(await screen.findByRole('button', { name: 'Editar' }))
    await userEvent.clear(screen.getByLabelText('Texto'))
    await userEvent.type(screen.getByLabelText('Texto'), 'Hasta 18 cuotas.')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(await screen.findByText('Texto guardado')).toBeInTheDocument()
    expect(await pedidos.find((p) => p.method === 'PATCH')!.json()).toEqual({ titulo: 'Financiación', contenido: 'Hasta 18 cuotas.' })
  })
})
