import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { api } from '../pruebas/mocks/manejadores'
import { servidor } from '../pruebas/mocks/servidor'
import { enviarMensaje, leerResumen } from './chat'

describe('leerResumen', () => {
  it('bloqueo definitivo', () => {
    expect(
      leerResumen({
        id_accion: 'a',
        tipo: 'bloquear_tarjeta',
        resumen: { ultimos4: '7890', tipo: 'bloqueada' },
      }),
    ).toEqual({ tipo: 'bloquear_tarjeta', ultimos4: '7890', tipo_bloqueo: 'bloqueada' })
  })

  it('campos que faltan no rompen la tarjeta', () => {
    expect(leerResumen({ id_accion: 'a', tipo: 'bloquear_tarjeta', resumen: {} })).toEqual({
      tipo: 'bloquear_tarjeta',
      ultimos4: '',
      tipo_bloqueo: 'bloqueo_temporal',
    })
    expect(leerResumen({ id_accion: 'a', tipo: 'transferir', resumen: {} })).toEqual({
      tipo: 'transferir',
      monto: '0',
      moneda: 'PEN',
      titular_destino: '',
      cuenta_origen: '',
      saldo_despues: '0',
    })
  })

  it('transferencia en dólares', () => {
    const r = leerResumen({
      id_accion: 'a',
      tipo: 'transferir',
      resumen: { monto: '5.00', moneda: 'USD' },
    })
    expect(r).toMatchObject({ monto: '5.00', moneda: 'USD' })
  })
})

describe('enviarMensaje', () => {
  it('una respuesta sin cuerpo no produce eventos', async () => {
    servidor.use(
      http.post(
        api('/chat/conversaciones/:id/mensajes'),
        () => new HttpResponse(null, { status: 200 }),
      ),
    )
    const eventos = []
    for await (const e of enviarMensaje('conv-1', { contenido: 'hola' })) eventos.push(e)
    expect(eventos).toEqual([])
  })
})
