import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { api } from '../pruebas/mocks/manejadores'
import { servidor } from '../pruebas/mocks/servidor'
import { iniciarSesionDePrueba, renderizarRuta } from '../pruebas/utilidades'

function abrir(id: string) {
  iniciarSesionDePrueba()
  return renderizarRuta(`/cuentas/${id}`)
}

describe('detalle de cuenta', () => {
  it('pide hasta 50 movimientos y muestra el saldo después de cada uno', async () => {
    let limite: string | null = null
    servidor.use(
      http.get(api('/cuentas/c-pen/movimientos'), ({ request }) => {
        limite = new URL(request.url).searchParams.get('limite')
        return HttpResponse.json([
          {
            id_movimiento: 'm1',
            tipo: 'cargo',
            monto: '184.50',
            descripcion: 'Compra Plaza Vea',
            canal: 'tarjeta',
            saldo_resultante: '4666.25',
            fecha: '2026-10-24T19:20:00Z',
          },
        ])
      }),
    )
    abrir('c-pen')
    expect(await screen.findByRole('heading', { name: 'Cuenta Simple Soles' })).toBeInTheDocument()
    const historial = await screen.findByRole('region', { name: 'Historial' })
    expect(await within(historial).findByText('Compra Plaza Vea')).toBeInTheDocument()
    expect(within(historial).getByLabelText('S/ 4,666.25')).toBeInTheDocument()
    expect(limite).toBe('50')
  })

  it('con saldos ocultos no muestra el saldo resultante', async () => {
    localStorage.setItem('banco.saldos-ocultos', '1')
    abrir('c-pen')
    const historial = await screen.findByRole('region', { name: 'Historial' })
    await within(historial).findByText('Compra Plaza Vea')
    expect(within(historial).queryByText('Saldo')).not.toBeInTheDocument()
  })

  it('cuenta sin movimientos', async () => {
    servidor.use(http.get(api('/cuentas/c-usd/movimientos'), () => HttpResponse.json([])))
    abrir('c-usd')
    expect(await screen.findByText('Esta cuenta aún no tiene movimientos.')).toBeInTheDocument()
  })

  it('una cuenta que no es del cliente', async () => {
    abrir('otra')
    expect(await screen.findByRole('alert')).toHaveTextContent('No encontramos esta cuenta.')
  })

  it('error de movimientos con reintento', async () => {
    servidor.use(
      http.get(api('/cuentas/c-pen/movimientos'), () => HttpResponse.json({}, { status: 500 }), {
        once: true,
      }),
    )
    abrir('c-pen')
    await userEvent.click(await screen.findByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText('Compra Plaza Vea')).toBeInTheDocument()
  })

  it('error de la posición', async () => {
    servidor.use(http.get(api('/cuentas'), () => HttpResponse.json({}, { status: 500 })))
    abrir('c-pen')
    expect(await screen.findByRole('alert')).toHaveTextContent('error inesperado')
  })

  it('la flecha vuelve al inicio', async () => {
    const { router } = abrir('c-pen')
    await userEvent.click(await screen.findByRole('link', { name: 'Volver' }))
    expect(router.state.location.pathname).toBe('/inicio')
  })
})
