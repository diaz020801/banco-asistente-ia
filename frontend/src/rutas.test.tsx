import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'
import { ErrorApi } from './api/errores'
import { crearClienteConsultas } from './consultas'
import { rutas } from './rutas'

function navegarA(ruta: string) {
  const router = createMemoryRouter(rutas, { initialEntries: [ruta] })
  render(<RouterProvider router={router} />)
  return router
}

describe('rutas', () => {
  it('la raíz muestra el inicio', () => {
    navegarA('/')
    expect(screen.getByRole('heading', { name: 'Banco Amazónico' })).toBeInTheDocument()
  })

  it('una ruta desconocida vuelve al inicio', () => {
    const router = navegarA('/no-existe')
    expect(router.state.location.pathname).toBe('/')
  })

  it('el catálogo (solo desarrollo) muestra los componentes y abre la hoja', async () => {
    navegarA('/diseno')
    expect(screen.getByRole('heading', { name: 'Catálogo' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Ocultar saldos' }))
    expect(screen.getAllByLabelText('Saldo oculto')).toHaveLength(2)
    await userEvent.click(screen.getByRole('button', { name: 'Abrir hoja inferior' }))
    expect(screen.getByRole('dialog', { name: 'Confirmar operación' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})

describe('reintentos de TanStack Query', () => {
  const reintentar = crearClienteConsultas().getDefaultOptions().queries?.retry as (
    fallos: number,
    error: unknown,
  ) => boolean

  it('no reintenta errores 4xx', () => {
    expect(reintentar(0, new ErrorApi(401, null))).toBe(false)
    expect(reintentar(0, new ErrorApi(409, null))).toBe(false)
  })

  it('reintenta dos veces los errores de red o del servidor', () => {
    expect(reintentar(0, new ErrorApi(0, null))).toBe(true)
    expect(reintentar(1, new ErrorApi(503, null))).toBe(true)
    expect(reintentar(2, new ErrorApi(503, null))).toBe(false)
  })
})
