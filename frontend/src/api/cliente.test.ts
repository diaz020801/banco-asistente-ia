import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { api } from '../pruebas/mocks/manejadores'
import { servidor } from '../pruebas/mocks/servidor'
import { pedir, pedirRespuesta } from './cliente'
import { ErrorApi, SIN_CONEXION } from './errores'
import { sesion } from './sesion'

const TOKEN = {
  access_token: 'jwt-sesion',
  token_type: 'bearer' as const,
  expira_en_s: 900,
  inactividad_max_s: 300,
}

function capturar() {
  const recibido: { auth: string | null; tipo: string | null; cuerpo: unknown; metodo: string } = {
    auth: null,
    tipo: null,
    cuerpo: null,
    metodo: '',
  }
  servidor.use(
    http.all(api('/eco'), async ({ request }) => {
      recibido.auth = request.headers.get('Authorization')
      recibido.tipo = request.headers.get('Content-Type')
      recibido.metodo = request.method
      recibido.cuerpo = request.method === 'POST' ? await request.json() : null
      return HttpResponse.json({ ok: true })
    }),
  )
  return recibido
}

describe('pedir', () => {
  it('manda el token de la sesión', async () => {
    sesion.iniciar(TOKEN)
    const recibido = capturar()
    await expect(pedir('/eco')).resolves.toEqual({ ok: true })
    expect(recibido.auth).toBe('Bearer jwt-sesion')
    expect(recibido.metodo).toBe('GET')
  })

  it('sin sesión no manda Authorization', async () => {
    const recibido = capturar()
    await pedir('/eco')
    expect(recibido.auth).toBeNull()
  })

  it('usa un token explícito (token_mfa) en lugar del de la sesión', async () => {
    sesion.iniciar(TOKEN)
    const recibido = capturar()
    await pedir('/eco', { token: 'jwt-mfa' })
    expect(recibido.auth).toBe('Bearer jwt-mfa')
  })

  it('token null no manda Authorization aunque haya sesión', async () => {
    sesion.iniciar(TOKEN)
    const recibido = capturar()
    await pedir('/eco', { token: null })
    expect(recibido.auth).toBeNull()
  })

  it('manda el cuerpo como JSON con sus cabeceras', async () => {
    const recibido = capturar()
    await pedir('/eco', { metodo: 'POST', cuerpo: { monto: '10.00' } })
    expect(recibido.cuerpo).toEqual({ monto: '10.00' })
    expect(recibido.tipo).toBe('application/json')
  })

  it('pasa cabeceras extra (X-Idempotency-Key)', async () => {
    let clave: string | null = null
    servidor.use(
      http.post(api('/eco'), ({ request }) => {
        clave = request.headers.get('X-Idempotency-Key')
        return HttpResponse.json({}, { status: 201 })
      }),
    )
    await pedir('/eco', { metodo: 'POST', cuerpo: {}, cabeceras: { 'X-Idempotency-Key': 'k-1' } })
    expect(clave).toBe('k-1')
  })

  it('204 devuelve undefined', async () => {
    servidor.use(http.post(api('/auth/logout'), () => new HttpResponse(null, { status: 204 })))
    await expect(pedir('/auth/logout', { metodo: 'POST' })).resolves.toBeUndefined()
  })
})

describe('errores', () => {
  it('convierte el error en ErrorApi con detail y X-Trace-Id', async () => {
    servidor.use(
      http.post(api('/transferencias'), () =>
        HttpResponse.json(
          { detail: 'Saldo insuficiente' },
          { status: 400, headers: { 'X-Trace-Id': 't-42' } },
        ),
      ),
    )
    const error = await pedir('/transferencias', { metodo: 'POST', cuerpo: {} }).catch((e) => e)
    expect(error).toBeInstanceOf(ErrorApi)
    expect(error).toMatchObject({ status: 400, detalle: 'Saldo insuficiente', traceId: 't-42' })
  })

  it('error sin JSON queda con detalle null', async () => {
    servidor.use(http.get(api('/eco'), () => new HttpResponse('Bad gateway', { status: 502 })))
    await expect(pedir('/eco')).rejects.toMatchObject({ status: 502, detalle: null })
  })

  it('401 con la sesión la cierra (vuelta al login)', async () => {
    sesion.iniciar(TOKEN)
    const alCerrar = vi.fn()
    const quitar = sesion.alCerrar(alCerrar)
    servidor.use(
      http.get(api('/cuentas'), () =>
        HttpResponse.json({ detail: 'Sesión vencida' }, { status: 401 }),
      ),
    )
    await expect(pedir('/cuentas')).rejects.toMatchObject({ status: 401 })
    expect(sesion.token()).toBeNull()
    expect(alCerrar).toHaveBeenCalledWith('expirada')
    quitar()
  })

  it('401 con otro token (clave errada en el login) no toca la sesión', async () => {
    sesion.iniciar(TOKEN)
    servidor.use(
      http.post(api('/auth/login'), () =>
        HttpResponse.json({ detail: 'Credenciales inválidas' }, { status: 401 }),
      ),
    )
    await expect(pedir('/auth/login', { metodo: 'POST', cuerpo: {}, token: null })).rejects.toThrow(
      'Credenciales inválidas',
    )
    expect(sesion.token()).toBe('jwt-sesion')
  })

  it('una respuesta tardía de una sesión anterior no cierra ni renueva la nueva', async () => {
    let responder: (r: Response) => void = () => undefined
    servidor.use(http.get(api('/cuentas'), () => new Promise<Response>((r) => (responder = r))))
    sesion.iniciar(TOKEN)
    const vieja = pedir('/cuentas').catch((e) => e)
    sesion.cerrar('salida')
    sesion.iniciar({ ...TOKEN, access_token: 'jwt-nuevo' })
    const actividad = sesion.ultimaActividad()
    await new Promise((r) => setTimeout(r, 5))
    responder(HttpResponse.json({ detail: 'vencida' }, { status: 401 }))
    await expect(vieja).resolves.toMatchObject({ status: 401 })
    expect(sesion.token()).toBe('jwt-nuevo')
    expect(sesion.ultimaActividad()).toBe(actividad)
  })

  it('sin red lanza ErrorApi con status 0', async () => {
    servidor.use(http.get(api('/eco'), () => HttpResponse.error()))
    await expect(pedir('/eco')).rejects.toMatchObject({ status: SIN_CONEXION })
  })

  it('una petición cancelada no se disfraza de error de red', async () => {
    servidor.use(http.get(api('/eco'), () => new Promise(() => {})))
    const control = new AbortController()
    const promesa = pedirRespuesta('/eco', { senal: control.signal })
    control.abort()
    await expect(promesa).rejects.toMatchObject({ name: 'AbortError' })
  })
})
