import { screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { expect, it } from 'vitest'
import { api, HISTORIAL_VACIO } from '../../pruebas/mocks/manejadores'
import { servidor } from '../../pruebas/mocks/servidor'
import { iniciarSesionDePrueba, renderizarRuta } from '../../pruebas/utilidades'

it('al volver al chat se recupera la conversación desde el servidor', async () => {
  let historiales = 0
  servidor.use(
    http.get(api('/chat/conversaciones/:id'), () => {
      historiales++
      return HttpResponse.json(
        historiales === 1
          ? HISTORIAL_VACIO
          : {
              ...HISTORIAL_VACIO,
              mensajes: [
                {
                  id_mensaje: 'm1',
                  rol: 'cliente',
                  contenido_enmascarado: '¿saldo?',
                  intencion: null,
                  confianza: null,
                  fecha: '2026-10-24T20:00:00Z',
                },
              ],
            },
      )
    }),
  )
  iniciarSesionDePrueba()
  const { router } = renderizarRuta('/asistente')
  await screen.findByText('Asistente IA Amazónico')
  await router.navigate('/inicio')
  // Que el chat se desmonte de verdad antes de volver.
  await screen.findByText('Tus cuentas')
  await router.navigate('/asistente')
  const conversacion = await screen.findByRole('list', { name: 'Conversación' })
  await waitFor(() => expect(within(conversacion).getByText('¿saldo?')).toBeInTheDocument())
  expect(historiales).toBe(2)
})
