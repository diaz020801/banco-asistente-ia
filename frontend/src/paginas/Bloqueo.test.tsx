import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { dispositivos, ErrorHuella, huellaSimulada } from '../lib/huella'
import { api, DESAFIO, DISPOSITIVO, TARJETAS } from '../pruebas/mocks/manejadores'
import { servidor } from '../pruebas/mocks/servidor'
import { iniciarSesionDePrueba, renderizarRuta } from '../pruebas/utilidades'

const REF = 'ref-cliente'

async function conHuellaActiva() {
  dispositivos.guardar(REF, DISPOSITIVO.id_dispositivo)
  await huellaSimulada.guardarClave(REF, DISPOSITIVO.clave_dispositivo_b64)
}

async function abrirBloqueo(nombre = 'Bloqueo temporal de la tarjeta 7890') {
  iniciarSesionDePrueba(REF)
  renderizarRuta('/operaciones')
  await userEvent.click(await screen.findByRole('button', { name: nombre }))
  return screen.getByRole('dialog', { name: 'Confirmar bloqueo' })
}

function capturarBloqueo() {
  const cuerpos: unknown[] = []
  servidor.use(
    http.post(api('/tarjetas/:id/bloqueo'), async ({ request }) => {
      const cuerpo = (await request.json()) as { tipo: 'bloqueo_temporal' }
      cuerpos.push(cuerpo)
      return HttpResponse.json({ ...TARJETAS[0], estado: cuerpo.tipo })
    }),
  )
  return cuerpos
}

async function escribirCodigo(codigo: string) {
  await userEvent.click(screen.getByLabelText('Dígito 1 de 6'))
  await userEvent.keyboard(codigo)
}

describe('bloqueo de tarjeta con step-up (F-05)', () => {
  it('solo ofrece las transiciones que permite el backend', async () => {
    iniciarSesionDePrueba(REF)
    renderizarRuta('/operaciones')
    // 7890 activa: temporal y definitivo. 1234 en bloqueo temporal: solo definitivo.
    expect(
      await screen.findByRole('button', { name: 'Bloqueo temporal de la tarjeta 7890' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Bloqueo definitivo de la tarjeta 7890' }),
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: 'Bloqueo temporal de la tarjeta 1234' }),
    ).not.toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Bloqueo definitivo de la tarjeta 1234' }),
    ).toBeInTheDocument()
  })

  it('una tarjeta bloqueada no tiene acciones', async () => {
    servidor.use(
      http.get(api('/tarjetas'), () =>
        HttpResponse.json([{ ...TARJETAS[0], estado: 'bloqueada' }]),
      ),
    )
    iniciarSesionDePrueba(REF)
    renderizarRuta('/operaciones')
    await screen.findByText('Bloqueada')
    expect(screen.queryByRole('button', { name: /de la tarjeta/ })).not.toBeInTheDocument()
  })

  it('sin huella registrada confirma con TOTP y actualiza la tarjeta', async () => {
    const cuerpos = capturarBloqueo()
    const hoja = await abrirBloqueo()
    expect(within(hoja).getByText('Bloqueo temporal · •••• 7890')).toBeInTheDocument()
    expect(within(hoja).queryByRole('button', { name: 'Usar mi huella' })).not.toBeInTheDocument()
    await escribirCodigo('849201')
    await userEvent.click(screen.getByRole('button', { name: 'Confirmar bloqueo temporal' }))
    expect(await screen.findByText(/quedó en bloqueo temporal/)).toBeInTheDocument()
    expect(cuerpos).toEqual([
      { tipo: 'bloqueo_temporal', step_up: { metodo: 'totp', codigo_totp: '849201' } },
    ])
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('con huella: pide el desafío ligado a ESTA operación y envía la firma', async () => {
    await conHuellaActiva()
    const desafios: unknown[] = []
    servidor.use(
      http.post(api('/auth/biometria/desafio'), async ({ request }) => {
        desafios.push({
          cuerpo: await request.json(),
          auth: request.headers.get('Authorization'),
        })
        return HttpResponse.json(DESAFIO)
      }),
    )
    const cuerpos = capturarBloqueo()
    await abrirBloqueo('Bloqueo definitivo de la tarjeta 7890')
    await userEvent.click(screen.getByRole('button', { name: 'Simular huella (desarrollo)' }))
    await screen.findByText(/quedó en/)
    expect(desafios).toEqual([
      {
        cuerpo: {
          id_dispositivo: DISPOSITIVO.id_dispositivo,
          operacion: { tipo: 'bloqueo', id_tarjeta: 't-1', estado: 'bloqueada' },
        },
        auth: 'Bearer jwt-sesion',
      },
    ])
    expect(cuerpos[0]).toEqual({
      tipo: 'bloqueada',
      step_up: {
        metodo: 'biometria',
        id_desafio: DESAFIO.id_desafio,
        firma: expect.stringMatching(/^[0-9a-f]{64}$/),
      },
    })
  })

  it('se puede pasar de huella a TOTP y volver', async () => {
    await conHuellaActiva()
    await abrirBloqueo()
    await userEvent.click(screen.getByRole('button', { name: 'Ingresar código TOTP' }))
    expect(screen.getByLabelText('Dígito 1 de 6')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Usar mi huella' }))
    expect(screen.getByRole('button', { name: 'Simular huella (desarrollo)' })).toBeInTheDocument()
  })

  it('step-up rechazado (403): muestra el detail y limpia el código', async () => {
    servidor.use(
      http.post(api('/tarjetas/:id/bloqueo'), () =>
        HttpResponse.json({ detail: 'Código incorrecto' }, { status: 403 }),
      ),
    )
    await abrirBloqueo()
    await escribirCodigo('000000')
    await userEvent.click(screen.getByRole('button', { name: 'Confirmar bloqueo temporal' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Código incorrecto')
    expect(screen.getByLabelText('Dígito 1 de 6')).toHaveValue('')
  })

  it('409 (ya estaba en ese estado): lo explica y al cerrar refresca la lista', async () => {
    let consultas = 0
    servidor.use(
      http.post(api('/tarjetas/:id/bloqueo'), () =>
        HttpResponse.json(
          { detail: 'La tarjeta ya está en estado bloqueo_temporal' },
          { status: 409 },
        ),
      ),
      http.get(api('/tarjetas'), () => {
        consultas++
        return HttpResponse.json(TARJETAS)
      }),
    )
    await abrirBloqueo()
    await escribirCodigo('849201')
    await userEvent.click(screen.getByRole('button', { name: 'Confirmar bloqueo temporal' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('ya está en estado')
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar' }))
    await waitFor(() => expect(consultas).toBe(2))
  })

  it('huella sin clave (cambió en el celular): pasa a TOTP y olvida el dispositivo', async () => {
    await conHuellaActiva()
    vi.spyOn(huellaSimulada, 'leerClave').mockRejectedValueOnce(new ErrorHuella('sin_clave'))
    await abrirBloqueo()
    await userEvent.click(screen.getByRole('button', { name: 'Simular huella (desarrollo)' }))
    expect(await screen.findByText(/Confirma con tu código TOTP/)).toBeInTheDocument()
    expect(screen.getByLabelText('Dígito 1 de 6')).toBeInTheDocument()
    expect(dispositivos.obtener(REF)).toBeNull()
  })

  it('dispositivo borrado en el servidor (404 del desafío): pasa a TOTP', async () => {
    await conHuellaActiva()
    servidor.use(
      http.post(api('/auth/biometria/desafio'), () =>
        HttpResponse.json({ detail: 'Dispositivo no encontrado' }, { status: 404 }),
      ),
    )
    await abrirBloqueo()
    await userEvent.click(screen.getByRole('button', { name: 'Simular huella (desarrollo)' }))
    expect(await screen.findByText(/Confirma con tu código TOTP/)).toBeInTheDocument()
    expect(dispositivos.obtener(REF)).toBeNull()
  })

  it('un 404 de la tarjeta NO borra la huella', async () => {
    await conHuellaActiva()
    servidor.use(
      http.post(api('/tarjetas/:id/bloqueo'), () =>
        HttpResponse.json({ detail: 'Tarjeta no encontrada' }, { status: 404 }),
      ),
    )
    await abrirBloqueo()
    await userEvent.click(screen.getByRole('button', { name: 'Simular huella (desarrollo)' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No encontramos')
    expect(dispositivos.obtener(REF)).toBe(DISPOSITIVO.id_dispositivo)
  })

  it('huella no reconocida o cancelada', async () => {
    await conHuellaActiva()
    const leer = vi.spyOn(huellaSimulada, 'leerClave')
    leer.mockRejectedValueOnce(new ErrorHuella('fallo'))
    await abrirBloqueo()
    const autorizar = screen.getByRole('button', { name: 'Simular huella (desarrollo)' })
    await userEvent.click(autorizar)
    expect(await screen.findByRole('alert')).toHaveTextContent('No se reconoció la huella')
    leer.mockRejectedValueOnce(new ErrorHuella('cancelada'))
    await userEvent.click(autorizar)
    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
  })
})
