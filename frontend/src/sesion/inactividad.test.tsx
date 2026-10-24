import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { pedir } from '../api/cliente'
import { sesion } from '../api/sesion'
import { api, TOKEN } from '../pruebas/mocks/manejadores'
import { servidor } from '../pruebas/mocks/servidor'
import { iniciarSesionDePrueba, renderizarRuta } from '../pruebas/utilidades'
import { ChipSesion } from './ChipSesion'
import { AVISO_ANTES_S, calcularInactividad, MARGEN_S, salir } from './ganchos'

const INICIO = new Date('2026-10-24T15:00:00Z').getTime()
const s = (segundos: number) => INICIO + segundos * 1000

describe('calcularInactividad (F-07)', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(INICIO)
    sesion.iniciar(TOKEN)
  })
  afterEach(() => vi.useRealTimers())

  it('recién iniciada quedan 5 min menos el margen', () => {
    expect(calcularInactividad(s(0))).toEqual({
      restanteS: 300 - MARGEN_S,
      aviso: false,
      renovable: true,
    })
  })

  it('avisa en el último minuto', () => {
    expect(calcularInactividad(s(300 - MARGEN_S - AVISO_ANTES_S)).aviso).toBe(true)
    expect(calcularInactividad(s(300 - MARGEN_S - AVISO_ANTES_S - 1)).aviso).toBe(false)
  })

  it('una petición con la sesión reinicia la cuenta', async () => {
    vi.setSystemTime(s(200))
    await pedir('/tarjetas')
    expect(calcularInactividad(s(200)).restanteS).toBe(300 - MARGEN_S)
  })

  it('nunca baja de 0', () => {
    expect(calcularInactividad(s(1000)).restanteS).toBe(0)
  })

  it('cerca de los 15 min manda el vencimiento del token y ya no es renovable', () => {
    vi.setSystemTime(s(850))
    sesion.marcarActividad()
    const estado = calcularInactividad(s(850))
    expect(estado.restanteS).toBe(900 - 850 - MARGEN_S)
    expect(estado.renovable).toBe(false)
  })
})

describe('salir', () => {
  it('llama a /auth/logout con el token y cierra la sesión una sola vez', async () => {
    const llamadas: (string | null)[] = []
    servidor.use(
      http.post(api('/auth/logout'), ({ request }) => {
        llamadas.push(request.headers.get('Authorization'))
        return new HttpResponse(null, { status: 204 })
      }),
    )
    iniciarSesionDePrueba()
    salir('inactividad')
    salir('inactividad')
    expect(sesion.motivoCierre()).toBe('inactividad')
    await waitFor(() => expect(llamadas).toEqual(['Bearer jwt-sesion']))
  })

  it('si el logout falla igual cierra la sesión local', async () => {
    servidor.use(http.post(api('/auth/logout'), () => HttpResponse.error()))
    iniciarSesionDePrueba()
    salir('salida')
    expect(sesion.token()).toBeNull()
  })
})

// En /asistente (provisional) no hay consultas: una respuesta de la API renovaría la actividad.
describe('aviso y cierre por inactividad en pantalla', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] })
    vi.setSystemTime(INICIO)
  })
  afterEach(() => vi.useRealTimers())

  const avanzar = async (segundos: number) => {
    await act(async () => {
      vi.advanceTimersByTime(segundos * 1000)
    })
  }

  it('el chip muestra el tiempo real y se pone rojo en el último minuto', async () => {
    sesion.iniciar(TOKEN)
    render(<ChipSesion />)
    expect(screen.getByText('Sesión 4:55')).toHaveClass('tabular')
    await avanzar(240)
    expect(
      screen.getByLabelText('La sesión vence en 0 min 55 s').closest('span.rounded-full'),
    ).toHaveClass('text-critico')
  })

  it('avisa en el último minuto y "Seguir conectado" renueva la sesión', async () => {
    let renovaciones = 0
    servidor.use(
      http.get(api('/tarjetas'), () => {
        renovaciones++
        return HttpResponse.json([])
      }),
    )
    iniciarSesionDePrueba()
    renderizarRuta('/asistente')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    await avanzar(300 - MARGEN_S - AVISO_ANTES_S)
    expect(screen.getByRole('dialog', { name: '¿Sigues ahí?' })).toHaveTextContent('60 s')
    // El reloj sigue simulado: volver al real haría saltar Date.now() a la hora de verdad.
    const usuario = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) })
    await usuario.click(screen.getByRole('button', { name: 'Seguir conectado' }))
    await act(async () => {
      await vi.waitFor(() => expect(renovaciones).toBe(1))
    })
    await avanzar(1)
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByText('Sesión 4:54')).toBeInTheDocument()
  })

  it('a los 5 min sin actividad cierra la sesión y lleva al login con el motivo', async () => {
    iniciarSesionDePrueba()
    const { router } = renderizarRuta('/asistente')
    await avanzar(300)
    vi.useRealTimers()
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
    expect(sesion.motivoCierre()).toBe('inactividad')
    expect(await screen.findByText(/tras 5 minutos sin actividad/)).toBeInTheDocument()
  })

  it('"Cerrar sesión" desde el aviso', async () => {
    iniciarSesionDePrueba()
    const { router } = renderizarRuta('/asistente')
    await avanzar(300 - MARGEN_S - AVISO_ANTES_S)
    vi.useRealTimers()
    await userEvent.click(
      screen.getAllByRole('button', { name: 'Cerrar sesión' }).find((b) => b.closest('dialog'))!,
    )
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
    expect(screen.getByText('Cerraste sesión de forma segura.')).toBeInTheDocument()
  })

  it('si "Seguir conectado" llega tarde (401) vuelve al login', async () => {
    servidor.use(
      http.get(api('/tarjetas'), () =>
        HttpResponse.json({ detail: 'Sesión cerrada por inactividad' }, { status: 401 }),
      ),
    )
    iniciarSesionDePrueba()
    const { router } = renderizarRuta('/asistente')
    await avanzar(300 - MARGEN_S - AVISO_ANTES_S)
    const usuario = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) })
    await usuario.click(screen.getByRole('button', { name: 'Seguir conectado' }))
    await act(async () => {
      await vi.waitFor(() => expect(router.state.location.pathname).toBe('/login'))
    })
    expect(sesion.motivoCierre()).toBe('expirada')
    expect(screen.getByText(/Tu sesión terminó/)).toBeInTheDocument()
  })

  it('cerca del vencimiento del token no ofrece renovar', async () => {
    sesion.iniciar({ ...TOKEN, expira_en_s: 120 })
    renderizarRuta('/asistente')
    await avanzar(120 - MARGEN_S - AVISO_ANTES_S)
    expect(screen.getByRole('dialog')).toHaveTextContent('la sesión llegó a su tiempo máximo')
    expect(screen.queryByRole('button', { name: 'Seguir conectado' })).not.toBeInTheDocument()
  })
})

describe('RutaProtegida (RNF-03)', () => {
  it.each(['/inicio', '/seguridad'])('%s sin sesión lleva al login', async (ruta) => {
    const { router } = renderizarRuta(ruta)
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  })

  it('un 401 de la API cierra la sesión y lleva al login', async () => {
    servidor.use(http.get(api('/tarjetas'), () => HttpResponse.json({}, { status: 401 })))
    iniciarSesionDePrueba()
    const { router } = renderizarRuta('/asistente')
    await act(async () => {
      await pedir('/tarjetas').catch(() => undefined)
    })
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  })
})
