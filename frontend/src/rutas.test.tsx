import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { ErrorApi } from './api/errores'
import { crearClienteConsultas } from './consultas'
import { iniciarSesionDePrueba, renderizarRuta } from './pruebas/utilidades'

describe('rutas', () => {
  it.each(['/', '/no-existe'])('sin sesión, %s lleva al login', async (ruta) => {
    const { router } = renderizarRuta(ruta)
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  })

  it.each([
    ['Operaciones', '/operaciones'],
    ['Asistente IA', '/asistente'],
    ['Seguridad', '/seguridad'],
    ['Inicio', '/inicio'],
  ])('la barra inferior lleva a %s y lo marca como actual', async (nombre, ruta) => {
    iniciarSesionDePrueba()
    const { router } = renderizarRuta('/seguridad')
    const nav = await screen.findByRole('navigation', { name: 'Navegación principal' })
    await userEvent.click(within(nav).getByRole('link', { name: new RegExp(nombre) }))
    expect(router.state.location.pathname).toBe(ruta)
    // Cada pantalla monta su propia barra: se vuelve a buscar.
    const navNueva = await screen.findByRole('navigation', { name: 'Navegación principal' })
    expect(within(navNueva).getByRole('link', { name: new RegExp(nombre) })).toHaveAttribute(
      'aria-current',
      'page',
    )
  })

  it('el catálogo (solo desarrollo) muestra los componentes y abre la hoja', async () => {
    renderizarRuta('/diseno')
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
