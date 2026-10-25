import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { api } from '../pruebas/mocks/manejadores'
import { servidor } from '../pruebas/mocks/servidor'
import { iniciarSesionDePrueba, renderizarRuta } from '../pruebas/utilidades'

function abrir() {
  iniciarSesionDePrueba()
  return renderizarRuta('/operaciones')
}

describe('Operaciones: mis tarjetas', () => {
  it('muestra solo los últimos 4 dígitos, la cuenta y el estado', async () => {
    abrir()
    expect(await screen.findByLabelText('Tarjeta terminada en 7890')).toBeInTheDocument()
    expect(screen.getByLabelText('Tarjeta terminada en 1234')).toBeInTheDocument()
    expect(await screen.findByText('Cuenta Simple Soles')).toBeInTheDocument()
    expect(screen.getByText('Activa')).toBeInTheDocument()
    // El chip del estado (el botón "Bloqueo temporal" de la otra tarjeta tiene otro nombre accesible).
    expect(
      screen.getAllByText('Bloqueo temporal').filter((e) => e.closest('button') === null),
    ).toHaveLength(1)
  })

  it('tarjeta bloqueada', async () => {
    servidor.use(
      http.get(api('/tarjetas'), () =>
        HttpResponse.json([
          { id_tarjeta: 't', id_cuenta: 'x', ultimos4: '0000', estado: 'bloqueada' },
        ]),
      ),
    )
    abrir()
    expect(await screen.findByText('Bloqueada')).toBeInTheDocument()
  })

  it('sin tarjetas', async () => {
    servidor.use(http.get(api('/tarjetas'), () => HttpResponse.json([])))
    abrir()
    expect(await screen.findByText('No tienes tarjetas.')).toBeInTheDocument()
  })

  it('error con reintento', async () => {
    servidor.use(
      http.get(api('/tarjetas'), () => HttpResponse.json({}, { status: 503 }), { once: true }),
    )
    abrir()
    await userEvent.click(await screen.findByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText('Activa')).toBeInTheDocument()
  })

  it('el asistente (provisional) tiene su pantalla', async () => {
    iniciarSesionDePrueba()
    renderizarRuta('/asistente')
    expect(await screen.findByRole('heading', { name: 'Asistente IA' })).toBeInTheDocument()
  })
})
