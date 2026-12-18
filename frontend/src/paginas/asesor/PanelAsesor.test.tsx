import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { claveDelAsesor } from '../../api/asesor'
import { sesion } from '../../api/sesion'
import type { DerivacionDetalleSalida } from '../../api/tipos'
import { api } from '../../pruebas/mocks/manejadores'
import { servidor } from '../../pruebas/mocks/servidor'
import { iniciarSesionDePrueba, renderizarRuta } from '../../pruebas/utilidades'

const CLAVE = 'clave-asesor-de-prueba'

const DERIVACION: DerivacionDetalleSalida = {
  id_derivacion: 'der-1',
  id_conversacion: 'conv-1',
  motivo: 'Confianza baja (0.50)',
  estado: 'pendiente',
  fecha: '2026-10-24T19:00:00Z',
  mensajes: [
    {
      id_mensaje: 'm1',
      rol: 'cliente',
      contenido_enmascarado: 'Mi DNI es [DNI_1], quiero renegociar mi hipoteca',
      intencion: null,
      confianza: null,
      fecha: '2026-10-24T19:00:00Z',
    },
    {
      id_mensaje: 'm2',
      rol: 'asistente',
      contenido_enmascarado: 'Te comunico con Martín Alvarado.',
      intencion: 'fuera_de_dominio',
      confianza: '0.50',
      fecha: '2026-10-24T19:00:01Z',
    },
  ],
}

// Como el backend: sin la clave correcta → 403.
function bandejaConClave(derivaciones: DerivacionDetalleSalida[] = [DERIVACION]) {
  const recibido: { respuestas: unknown[]; cerradas: string[] } = { respuestas: [], cerradas: [] }
  const conClave = (request: Request) => request.headers.get('X-Asesor-Key') === CLAVE
  const prohibido = () =>
    HttpResponse.json({ detail: 'Se requiere la clave de asesor' }, { status: 403 })
  servidor.use(
    http.get(api('/asesor/derivaciones'), ({ request }) =>
      conClave(request) ? HttpResponse.json(derivaciones) : prohibido(),
    ),
    http.post(api('/asesor/derivaciones/:id/mensajes'), async ({ request }) => {
      if (!conClave(request)) return prohibido()
      recibido.respuestas.push(await request.json())
      return HttpResponse.json(
        { ...DERIVACION.mensajes[0], id_mensaje: 'm3', rol: 'asesor' },
        { status: 201 },
      )
    }),
    http.post(api('/asesor/derivaciones/:id/cerrar'), ({ request, params }) => {
      if (!conClave(request)) return prohibido()
      recibido.cerradas.push(params.id as string)
      return HttpResponse.json({ ...DERIVACION, estado: 'cerrada' })
    }),
  )
  return recibido
}

async function entrar(clave = CLAVE) {
  iniciarSesionDePrueba()
  const resultado = renderizarRuta('/asesor')
  await userEvent.type(await screen.findByLabelText('Clave de asesor'), clave)
  await userEvent.click(screen.getByRole('button', { name: 'Entrar al panel' }))
  return resultado
}

describe('panel del asesor (F-08)', () => {
  it('se llega desde Seguridad y no muestra la barra del cliente', async () => {
    iniciarSesionDePrueba()
    const { router } = renderizarRuta('/seguridad')
    await userEvent.click(await screen.findByRole('link', { name: /Panel del asesor/ }))
    expect(router.state.location.pathname).toBe('/asesor')
    expect(
      screen.queryByRole('navigation', { name: 'Navegación principal' }),
    ).not.toBeInTheDocument()
  })

  it('sin sesión lleva al login (la API exige sesión)', async () => {
    const { router } = renderizarRuta('/asesor')
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  })

  it('clave incorrecta (403): no entra', async () => {
    bandejaConClave()
    await entrar('otra-clave')
    expect(await screen.findByRole('alert')).toHaveTextContent('Clave de asesor incorrecta.')
    expect(claveDelAsesor.obtener()).toBeNull()
  })

  it('con la clave ve la bandeja con el historial enmascarado', async () => {
    bandejaConClave()
    await entrar()
    expect(await screen.findByText('1 conversación abierta')).toBeInTheDocument()
    expect(screen.getByText('Pendiente')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /Confianza baja/ }))
    const historial = screen.getByRole('list', { name: 'Historial' })
    expect(within(historial).getByText('[DNI_1]')).toBeInTheDocument()
    expect(within(historial).getByText('Te comunico con Martín Alvarado.')).toBeInTheDocument()
    expect(
      screen.getByText('Historial enmascarado: no se muestran datos personales'),
    ).toBeInTheDocument()
  })

  it('responde y cierra la atención', async () => {
    const recibido = bandejaConClave()
    await entrar()
    await userEvent.click(await screen.findByRole('button', { name: /Confianza baja/ }))
    const enviar = screen.getByRole('button', { name: 'Enviar' })
    expect(enviar).toBeDisabled()
    await userEvent.type(screen.getByLabelText('Responder al cliente'), 'Hola, soy Martín.')
    await userEvent.click(enviar)
    await waitFor(() => expect(recibido.respuestas).toEqual([{ contenido: 'Hola, soy Martín.' }]))
    expect(screen.getByLabelText('Responder al cliente')).toHaveValue('')
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar atención' }))
    await waitFor(() => expect(recibido.cerradas).toEqual(['der-1']))
    expect(await screen.findByText('1 conversación abierta')).toBeInTheDocument()
  })

  it('volver a la bandeja desde el detalle', async () => {
    bandejaConClave()
    await entrar()
    await userEvent.click(await screen.findByRole('button', { name: /Confianza baja/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Bandeja' }))
    expect(screen.getByText('1 conversación abierta')).toBeInTheDocument()
  })

  it('derivación ya cerrada por otro (409) al responder', async () => {
    bandejaConClave()
    servidor.use(
      http.post(api('/asesor/derivaciones/:id/mensajes'), () =>
        HttpResponse.json({ detail: 'La derivación ya está cerrada' }, { status: 409 }),
      ),
    )
    await entrar()
    await userEvent.click(await screen.findByRole('button', { name: /Confianza baja/ }))
    await userEvent.type(screen.getByLabelText('Responder al cliente'), 'hola')
    await userEvent.click(screen.getByRole('button', { name: 'Enviar' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('La derivación ya está cerrada')
  })

  it('bandeja vacía', async () => {
    bandejaConClave([])
    await entrar()
    expect(await screen.findByText('No hay conversaciones derivadas.')).toBeInTheDocument()
  })

  it('la clave se recuerda al volver al panel y se olvida al cerrar sesión', async () => {
    bandejaConClave()
    const { router } = await entrar()
    await screen.findByText('1 conversación abierta')
    await router.navigate('/seguridad')
    await screen.findByRole('heading', { name: 'Seguridad' })
    await router.navigate('/asesor')
    expect(await screen.findByText('1 conversación abierta')).toBeInTheDocument()
    sesion.cerrar('salida')
    expect(claveDelAsesor.obtener()).toBeNull()
  })

  it('si la clave deja de valer, vuelve a pedirla', async () => {
    let llamadas = 0
    servidor.use(
      http.get(api('/asesor/derivaciones'), () => {
        llamadas++
        return llamadas === 1
          ? HttpResponse.json([DERIVACION])
          : HttpResponse.json({ detail: 'Se requiere la clave de asesor' }, { status: 403 })
      }),
    )
    claveDelAsesor.fijar(CLAVE)
    iniciarSesionDePrueba()
    renderizarRuta('/asesor')
    expect(await screen.findByText('1 conversación abierta')).toBeInTheDocument()
    // El rechazo llega con el siguiente sondeo de la bandeja (SONDEO_BANDEJA_MS = 5 s).
    expect(
      await screen.findByText('La clave de asesor ya no es válida.', {}, { timeout: 8000 }),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Clave de asesor')).toBeInTheDocument()
  }, 12_000)

  it('error de red en la bandeja con reintento', async () => {
    servidor.use(http.get(api('/asesor/derivaciones'), () => HttpResponse.error()))
    claveDelAsesor.fijar(CLAVE)
    iniciarSesionDePrueba()
    renderizarRuta('/asesor')
    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo conectar')
    expect(screen.getByRole('button', { name: 'Reintentar' })).toBeInTheDocument()
  })
})
