import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { sesion } from '../../api/sesion'
import type { LoginCrear } from '../../api/tipos'
import { dispositivos, huellaSimulada, referenciaCliente } from '../../lib/huella'
import { api, DESAFIO, DISPOSITIVO, LOGIN, TECLADO } from '../../pruebas/mocks/manejadores'
import { servidor } from '../../pruebas/mocks/servidor'
import { renderizarRuta } from '../../pruebas/utilidades'

const CLAVE = '123456'

async function llenarCredenciales(clave = CLAVE) {
  await userEvent.type(await screen.findByLabelText('Número de documento'), '45678912')
  await userEvent.type(screen.getByLabelText('N.° de tarjeta de débito'), '4557891234567890')
  const teclado = await screen.findByRole('button', { name: '7' })
  const grilla = teclado.parentElement!
  for (const d of clave) await userEvent.click(within(grilla).getByRole('button', { name: d }))
}

const ingresar = () => userEvent.click(screen.getByRole('button', { name: /Iniciar sesión/ }))

function capturarLogin() {
  const cuerpos: LoginCrear[] = []
  servidor.use(
    http.post(api('/auth/login'), async ({ request }) => {
      cuerpos.push((await request.json()) as LoginCrear)
      return HttpResponse.json(LOGIN)
    }),
  )
  return cuerpos
}

describe('credenciales y teclado aleatorio (RNF-03)', () => {
  it('envía las POSICIONES tocadas, nunca los dígitos de la clave', async () => {
    const cuerpos = capturarLogin()
    renderizarRuta('/login')
    await llenarCredenciales('123456')
    await ingresar()
    await screen.findByText('Segundo factor')
    // Teclado [7,2,9,0,4,1,5,8,3,6]: el 1 está en la posición 5, el 2 en la 1, etc.
    expect(cuerpos[0]).toEqual({
      tipo_documento: 'DNI',
      documento: '45678912',
      numero_tarjeta: '4557891234567890',
      id_teclado: TECLADO.id_teclado,
      posiciones: [5, 1, 8, 4, 6, 9],
    })
    expect(cuerpos[0]!.posiciones).not.toEqual([1, 2, 3, 4, 5, 6])
    expect(Object.keys(cuerpos[0]!)).not.toContain('clave')
  })

  it('valida en el cliente antes de llamar a la API', async () => {
    const cuerpos = capturarLogin()
    renderizarRuta('/login')
    await screen.findByRole('button', { name: '7' })
    await ingresar()
    expect(screen.getByText('El DNI tiene 8 dígitos')).toBeInTheDocument()
    expect(screen.getByText('La tarjeta tiene de 13 a 19 dígitos')).toBeInTheDocument()
    expect(screen.getByText('Ingresa tu clave de 6 dígitos')).toBeInTheDocument()
    expect(cuerpos).toHaveLength(0)
  })

  it('el formato del documento depende del tipo (RUC 11 dígitos)', async () => {
    renderizarRuta('/login')
    await userEvent.click(await screen.findByText('RUC'))
    await userEvent.type(screen.getByLabelText('Número de documento'), '45678912')
    await ingresar()
    expect(screen.getByText('El RUC tiene 11 dígitos')).toBeInTheDocument()
  })

  it('agrupa la tarjeta de 4 en 4 y descarta lo que no es dígito', async () => {
    renderizarRuta('/login')
    const campo = await screen.findByLabelText('N.° de tarjeta de débito')
    await userEvent.type(campo, '4557-8912 abc3456')
    expect(campo).toHaveValue('4557 8912 3456')
  })

  it('borrar y limpiar la clave', async () => {
    renderizarRuta('/login')
    await llenarCredenciales('12')
    expect(screen.getByText('2 de 6 dígitos')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Borrar' }))
    expect(screen.getByText('1 de 6 dígitos')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Limpiar' }))
    expect(screen.getByText('0 de 6 dígitos')).toBeInTheDocument()
  })

  it('después de 6 dígitos el teclado no acepta más', async () => {
    renderizarRuta('/login')
    await llenarCredenciales('123456')
    expect(screen.getByRole('button', { name: '7' })).toBeDisabled()
  })

  it('clave errada (401): muestra el detail y pide un teclado nuevo', async () => {
    let teclados = 0
    servidor.use(
      http.get(api('/auth/teclado'), () => {
        teclados++
        return HttpResponse.json(TECLADO)
      }),
      http.post(api('/auth/login'), () =>
        HttpResponse.json({ detail: 'Documento, tarjeta o clave incorrectos' }, { status: 401 }),
      ),
    )
    renderizarRuta('/login')
    await llenarCredenciales()
    await ingresar()
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Documento, tarjeta o clave incorrectos',
    )
    await waitFor(() => expect(teclados).toBe(2))
    expect(screen.getByText('0 de 6 dígitos')).toBeInTheDocument()
  })

  it('cuenta bloqueada (403): muestra hasta cuándo', async () => {
    servidor.use(
      http.post(api('/auth/login'), () =>
        HttpResponse.json({ detail: 'Cuenta bloqueada hasta las 15:30' }, { status: 403 }),
      ),
    )
    renderizarRuta('/login')
    await llenarCredenciales()
    await ingresar()
    expect(await screen.findByRole('alert')).toHaveTextContent('Cuenta bloqueada hasta las 15:30')
  })

  it('demasiados intentos (429)', async () => {
    servidor.use(
      http.post(api('/auth/login'), () => HttpResponse.json({ detail: 'x' }, { status: 429 })),
    )
    renderizarRuta('/login')
    await llenarCredenciales()
    await ingresar()
    expect(await screen.findByRole('alert')).toHaveTextContent('Espera un minuto')
  })

  it('si el teclado no carga se puede reintentar', async () => {
    servidor.use(http.get(api('/auth/teclado'), () => HttpResponse.error(), { once: true }))
    renderizarRuta('/login')
    await userEvent.click(await screen.findByRole('button', { name: /Reintentar/ }))
    expect(await screen.findByRole('button', { name: '7' })).toBeInTheDocument()
  })

  it('muestra por qué se cerró la sesión anterior', async () => {
    renderizarRuta('/login', { motivo: 'inactividad' })
    expect(await screen.findByText(/tras 5 minutos sin actividad/)).toBeInTheDocument()
  })

  it('en desarrollo indica que la conexión es local (sin TLS)', async () => {
    renderizarRuta('/login')
    expect(await screen.findByText('Desarrollo local')).toBeInTheDocument()
  })

  it('con sesión activa redirige al inicio', async () => {
    sesion.iniciar({
      access_token: 't',
      token_type: 'bearer',
      expira_en_s: 900,
      inactividad_max_s: 300,
    })
    const { router } = renderizarRuta('/login')
    await waitFor(() => expect(router.state.location.pathname).toBe('/inicio'))
  })
})

describe('segundo factor TOTP', () => {
  async function hastaElSegundoFactor() {
    renderizarRuta('/login')
    await llenarCredenciales()
    await ingresar()
    await screen.findByText('Segundo factor')
  }

  it('con el código correcto inicia la sesión y entra al inicio', async () => {
    let autorizacion: string | null = null
    servidor.use(
      http.post(api('/auth/mfa/totp'), ({ request }) => {
        autorizacion = request.headers.get('Authorization')
        return HttpResponse.json({
          access_token: 'jwt-sesion',
          token_type: 'bearer',
          expira_en_s: 900,
          inactividad_max_s: 300,
        })
      }),
    )
    await hastaElSegundoFactor()
    await userEvent.click(screen.getByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('849201')
    expect(await screen.findByRole('heading', { name: 'Bienvenido' })).toBeInTheDocument()
    expect(autorizacion).toBe('Bearer jwt-mfa')
    expect(sesion.token()).toBe('jwt-sesion')
    expect(sesion.referencia()).toBe(await referenciaCliente('DNI', '45678912'))
  })

  it('código incorrecto (401): muestra el detail y limpia el código', async () => {
    servidor.use(
      http.post(api('/auth/mfa/totp'), () =>
        HttpResponse.json({ detail: 'Código incorrecto' }, { status: 401 }),
      ),
    )
    await hastaElSegundoFactor()
    await userEvent.click(screen.getByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('000000')
    expect(await screen.findByRole('alert')).toHaveTextContent('Código incorrecto')
    expect(screen.getByLabelText('Dígito 1 de 6')).toHaveValue('')
    expect(sesion.token()).toBeNull()
  })

  it('al tercer fallo (403) vuelve a las credenciales con el aviso', async () => {
    servidor.use(
      http.post(api('/auth/mfa/totp'), () =>
        HttpResponse.json({ detail: 'Cuenta bloqueada por 30 minutos' }, { status: 403 }),
      ),
    )
    await hastaElSegundoFactor()
    await userEvent.click(screen.getByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('000000')
    expect(await screen.findByText('Cuenta bloqueada por 30 minutos')).toBeInTheDocument()
    expect(screen.getByLabelText('Número de documento')).toBeInTheDocument()
  })

  it('el botón Verificar envía el código', async () => {
    await hastaElSegundoFactor()
    const verificar = screen.getByRole('button', { name: 'Verificar' })
    expect(verificar).toBeDisabled()
    await userEvent.click(screen.getByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('12345')
    servidor.use(
      http.post(api('/auth/mfa/totp'), () => HttpResponse.json({ detail: 'x' }, { status: 401 })),
    )
    await userEvent.keyboard('6')
    await screen.findByRole('alert')
    await userEvent.click(screen.getByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('12345')
    expect(verificar).toBeDisabled()
  })

  it('primer ingreso: enrola el TOTP con QR, enlace otpauth y la clave a mano', async () => {
    servidor.use(
      http.post(api('/auth/login'), () =>
        HttpResponse.json({ ...LOGIN, requiere_enrolar_totp: true }),
      ),
    )
    await hastaElSegundoFactor()
    expect(await screen.findByAltText('Código QR para activar el token digital')).toHaveAttribute(
      'src',
      'data:image/png;base64,iVBORw0KGgo=',
    )
    expect(screen.getByText('JBSWY3DPEHPK3PXP')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Abrir en mi app autenticadora/ })).toHaveAttribute(
      'href',
      expect.stringMatching(/^otpauth:\/\/totp\//),
    )
    await userEvent.click(screen.getByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('849201')
    expect(await screen.findByRole('heading', { name: 'Bienvenido' })).toBeInTheDocument()
  })

  it('si el enrolamiento falla lo muestra', async () => {
    servidor.use(
      http.post(api('/auth/login'), () =>
        HttpResponse.json({ ...LOGIN, requiere_enrolar_totp: true }),
      ),
      http.post(api('/auth/mfa/totp/enrolar'), () =>
        HttpResponse.json({ detail: 'El TOTP ya está activo' }, { status: 409 }),
      ),
    )
    await hastaElSegundoFactor()
    expect(await screen.findByRole('alert')).toHaveTextContent('El TOTP ya está activo')
  })
})

describe('vencimiento del token_mfa', () => {
  it('al llegar a 0 vuelve a las credenciales', async () => {
    servidor.use(
      http.post(api('/auth/login'), () => HttpResponse.json({ ...LOGIN, expira_en_s: 1 })),
    )
    renderizarRuta('/login')
    await llenarCredenciales()
    await ingresar()
    expect(await screen.findByText('Segundo factor')).toBeInTheDocument()
    expect(
      await screen.findByText(/Se acabó el tiempo para el segundo factor/, {}, { timeout: 3000 }),
    ).toBeInTheDocument()
  })
})

describe('segundo factor con huella (simulada en desarrollo)', () => {
  async function conDispositivo() {
    const ref = await referenciaCliente('DNI', '45678912')
    dispositivos.guardar(ref, DISPOSITIVO.id_dispositivo)
    await huellaSimulada.guardarClave(ref, DISPOSITIVO.clave_dispositivo_b64)
    servidor.use(
      http.post(api('/auth/login'), () =>
        HttpResponse.json({ ...LOGIN, metodos_mfa: ['totp', 'biometria'] }),
      ),
    )
    return ref
  }

  it('firma el desafío con la clave del dispositivo y entra', async () => {
    await conDispositivo()
    const pedidos: unknown[] = []
    servidor.use(
      http.post(api('/auth/biometria/desafio'), async ({ request }) => {
        pedidos.push(await request.json())
        return HttpResponse.json(DESAFIO)
      }),
      http.post(api('/auth/biometria/verificar'), async ({ request }) => {
        pedidos.push(await request.json())
        return HttpResponse.json({
          access_token: 'jwt-huella',
          token_type: 'bearer',
          expira_en_s: 900,
          inactividad_max_s: 300,
        })
      }),
    )
    renderizarRuta('/login')
    await llenarCredenciales()
    await ingresar()
    expect(await screen.findByRole('tab', { name: 'Huella' })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    await userEvent.click(screen.getByRole('button', { name: 'Simular huella (desarrollo)' }))
    expect(await screen.findByRole('heading', { name: 'Bienvenido' })).toBeInTheDocument()
    expect(sesion.token()).toBe('jwt-huella')
    // Login: sin `operacion`. La firma es HMAC-SHA256 en hex (64 caracteres).
    expect(pedidos[0]).toEqual({ id_dispositivo: DISPOSITIVO.id_dispositivo })
    expect(pedidos[1]).toEqual({
      id_desafio: DESAFIO.id_desafio,
      firma: expect.stringMatching(/^[0-9a-f]{64}$/),
    })
  })

  it('se puede cambiar a TOTP', async () => {
    await conDispositivo()
    renderizarRuta('/login')
    await llenarCredenciales()
    await ingresar()
    await userEvent.click(await screen.findByRole('tab', { name: 'Código TOTP' }))
    expect(screen.getByLabelText('Dígito 1 de 6')).toBeInTheDocument()
  })

  it('sin clave guardada (huella cambió): olvida el dispositivo y pasa a TOTP con aviso', async () => {
    const ref = await conDispositivo()
    await huellaSimulada.borrarClave(ref)
    renderizarRuta('/login')
    await llenarCredenciales()
    await ingresar()
    await userEvent.click(
      await screen.findByRole('button', { name: 'Simular huella (desarrollo)' }),
    )
    expect(await screen.findByText(/La huella de este celular cambió/)).toBeInTheDocument()
    expect(dispositivos.obtener(ref)).toBeNull()
    expect(screen.queryByRole('tab')).not.toBeInTheDocument()
  })

  it('dispositivo borrado en el servidor (404): también vuelve a TOTP', async () => {
    const ref = await conDispositivo()
    servidor.use(
      http.post(api('/auth/biometria/desafio'), () =>
        HttpResponse.json({ detail: 'Dispositivo no encontrado' }, { status: 404 }),
      ),
    )
    renderizarRuta('/login')
    await llenarCredenciales()
    await ingresar()
    await userEvent.click(
      await screen.findByRole('button', { name: 'Simular huella (desarrollo)' }),
    )
    expect(await screen.findByText(/La huella de este celular cambió/)).toBeInTheDocument()
    expect(dispositivos.obtener(ref)).toBeNull()
  })

  it('firma rechazada (401): muestra el detail', async () => {
    await conDispositivo()
    servidor.use(
      http.post(api('/auth/biometria/verificar'), () =>
        HttpResponse.json({ detail: 'Firma inválida' }, { status: 401 }),
      ),
    )
    renderizarRuta('/login')
    await llenarCredenciales()
    await ingresar()
    await userEvent.click(
      await screen.findByRole('button', { name: 'Simular huella (desarrollo)' }),
    )
    expect(await screen.findByRole('alert')).toHaveTextContent('Firma inválida')
  })

  it('huella cancelada: no muestra error', async () => {
    await conDispositivo()
    vi.spyOn(huellaSimulada, 'leerClave').mockRejectedValueOnce(
      Object.assign(new (await import('../../lib/huella')).ErrorHuella('cancelada')),
    )
    renderizarRuta('/login')
    await llenarCredenciales()
    await ingresar()
    await userEvent.click(
      await screen.findByRole('button', { name: 'Simular huella (desarrollo)' }),
    )
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Simular huella (desarrollo)' })).toBeEnabled(),
    )
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('huella no reconocida: pide intentar otra vez', async () => {
    await conDispositivo()
    const { ErrorHuella } = await import('../../lib/huella')
    vi.spyOn(huellaSimulada, 'leerClave').mockRejectedValueOnce(new ErrorHuella('fallo'))
    renderizarRuta('/login')
    await llenarCredenciales()
    await ingresar()
    await userEvent.click(
      await screen.findByRole('button', { name: 'Simular huella (desarrollo)' }),
    )
    expect(await screen.findByRole('alert')).toHaveTextContent('No se reconoció la huella')
  })
})
