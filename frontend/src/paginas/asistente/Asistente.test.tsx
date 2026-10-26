import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { dispositivos, huellaSimulada } from '../../lib/huella'
import {
  ACCION_CONFIRMADA,
  CONVERSACION,
  api,
  DESAFIO,
  DISPOSITIVO,
  DONE,
  EVENTOS_SALDO,
  HISTORIAL_VACIO,
  META_SALDO,
  respuestaSse,
} from '../../pruebas/mocks/manejadores'
import { servidor } from '../../pruebas/mocks/servidor'
import { iniciarSesionDePrueba, renderizarRuta } from '../../pruebas/utilidades'

const REF = 'ref-cliente'

async function abrirChat() {
  iniciarSesionDePrueba(REF)
  const resultado = renderizarRuta('/asistente')
  await screen.findByText('Asistente IA Amazónico')
  await waitFor(() => expect(screen.getByLabelText('Escribe tu consulta')).toBeEnabled())
  return resultado
}

async function escribir(texto: string) {
  await userEvent.type(screen.getByLabelText('Escribe tu consulta'), texto)
  await userEvent.click(screen.getByRole('button', { name: 'Enviar' }))
}

function capturarMensajes(eventos: [string, unknown][] = EVENTOS_SALDO) {
  const cuerpos: unknown[] = []
  servidor.use(
    http.post(api('/chat/conversaciones/:id/mensajes'), async ({ request }) => {
      cuerpos.push(await request.json())
      return respuestaSse(eventos)
    }),
  )
  return cuerpos
}

const conversacion = () => screen.getByRole('list', { name: 'Conversación' })

const ACCION_BLOQUEO: [string, unknown][] = [
  ['meta', { ...META_SALDO, intencion: 'bloquear_tarjeta' }],
  ['token', { texto: 'Preparé el bloqueo temporal de tu tarjeta terminada en 7890.' }],
  [
    'accion',
    {
      id_accion: 'acc-1',
      tipo: 'bloquear_tarjeta',
      resumen: { ultimos4: '7890', tipo: 'bloqueo_temporal' },
    },
  ],
  ['done', DONE],
]

describe('chat con el asistente (F-04)', () => {
  it('muestra el modelo activo y la bienvenida con sugerencias', async () => {
    await abrirChat()
    expect(screen.getByText(/llama3\.1:8b 1\.0 · azul/)).toBeInTheDocument()
    expect(screen.getByRole('list', { name: 'Sugerencias' })).toBeInTheDocument()
  })

  it('arma la respuesta con los fragmentos del stream y muestra los datos reales', async () => {
    capturarMensajes()
    await abrirChat()
    await escribir('¿Cuánto tengo?')
    const lista = conversacion()
    expect(
      await within(lista).findByText('Tu Cuenta Simple Soles tiene S/ 4,850.75.'),
    ).toBeInTheDocument()
    expect(within(lista).getByText('consultar_saldo · 95 %')).toBeInTheDocument()
    expect(
      within(lista).getByText('plantilla · primer fragmento 80 ms · total 120 ms'),
    ).toBeInTheDocument()
    expect(screen.queryByRole('list', { name: 'Sugerencias' })).not.toBeInTheDocument()
  })

  it('las sugerencias envían el mensaje', async () => {
    const cuerpos = capturarMensajes()
    await abrirChat()
    await userEvent.click(screen.getByRole('button', { name: '¿Cuánto tengo en mi cuenta?' }))
    await within(conversacion()).findByText(/tiene S\/ 4,850\.75/)
    expect(cuerpos).toEqual([{ contenido: '¿Cuánto tengo en mi cuenta?' }])
  })

  it('RNF-02: el CCI sale enmascarado y su valor solo en entidades', async () => {
    const cuerpos = capturarMensajes()
    await abrirChat()
    await escribir('transfiere 50 al 00219311223344012012')
    await within(conversacion()).findByText(/tiene S\/ 4,850\.75/)
    expect(cuerpos).toEqual([
      {
        contenido: 'transfiere 50 al [CCI_1]',
        entidades: { '[CCI_1]': '00219311223344012012' },
      },
    ])
    expect(within(conversacion()).getByText('[CCI_1]')).toBeInTheDocument()
    expect(within(conversacion()).queryByText(/00219311223344012012/)).not.toBeInTheDocument()
    expect(screen.getByText('Capa 1: CCI enmascarado en el celular')).toBeInTheDocument()
  })

  it('con varios datos protegidos el chip va en plural', async () => {
    capturarMensajes()
    await abrirChat()
    await escribir('soy 45678912, transfiere 50 al 00219311223344012012')
    await within(conversacion()).findByText(/tiene S\/ 4,850\.75/)
    expect(screen.getByText('Capa 1: DNI, CCI enmascarados en el celular')).toBeInTheDocument()
  })

  it('Enter envía y Shift+Enter agrega una línea', async () => {
    const cuerpos = capturarMensajes()
    await abrirChat()
    const campo = screen.getByLabelText('Escribe tu consulta')
    await userEvent.type(campo, 'hola{Shift>}{Enter}{/Shift}qué tal{Enter}')
    await within(conversacion()).findByText(/tiene S\/ 4,850\.75/)
    expect(cuerpos).toEqual([{ contenido: 'hola\nqué tal' }])
    expect(campo).toHaveValue('')
  })

  it('no envía mensajes vacíos', async () => {
    const cuerpos = capturarMensajes()
    await abrirChat()
    await userEvent.type(screen.getByLabelText('Escribe tu consulta'), '   {Enter}')
    expect(screen.getByRole('button', { name: 'Enviar' })).toBeDisabled()
    expect(cuerpos).toEqual([])
  })

  it('las fuentes del RAG se muestran como chips', async () => {
    capturarMensajes([
      ['meta', { ...META_SALDO, intencion: 'consulta_producto' }],
      ['token', { texto: 'El plazo fijo a 360 días paga 6,85 %.' }],
      ['done', { ...DONE, origen: 'llm', fuentes: ['Tarifario 2026', 'Tasas pasivas'] }],
    ])
    await abrirChat()
    await escribir('¿tasa del plazo fijo?')
    expect(await screen.findByText('Fuente: Tarifario 2026')).toBeInTheDocument()
    expect(screen.getByText('Fuente: Tasas pasivas')).toBeInTheDocument()
  })

  it('si el stream se corta antes de done, ofrece reintentar el mismo mensaje', async () => {
    let intentos = 0
    servidor.use(
      http.post(api('/chat/conversaciones/:id/mensajes'), () => {
        intentos++
        return intentos === 1
          ? respuestaSse([['token', { texto: 'Tu sal' }]], { cortar: true })
          : respuestaSse(EVENTOS_SALDO)
      }),
    )
    await abrirChat()
    await escribir('¿saldo?')
    const alerta = await within(conversacion()).findByRole('alert')
    expect(alerta).toHaveTextContent('No se pudo conectar')
    await userEvent.click(within(alerta).getByRole('button', { name: 'Reintentar' }))
    expect(await within(conversacion()).findByText(/tiene S\/ 4,850\.75/)).toBeInTheDocument()
    expect(within(conversacion()).queryByRole('alert')).not.toBeInTheDocument()
    expect(intentos).toBe(2)
  })

  it('un stream que termina sin done también se marca como incompleto', async () => {
    capturarMensajes([['token', { texto: 'hola' }]])
    await abrirChat()
    await escribir('¿saldo?')
    expect(await within(conversacion()).findByRole('alert')).toHaveTextContent(
      'La respuesta no se pudo completar.',
    )
  })

  it('503 (sin modelo activo) al enviar', async () => {
    servidor.use(
      http.post(api('/chat/conversaciones/:id/mensajes'), () =>
        HttpResponse.json({ detail: 'No hay modelo' }, { status: 503 }),
      ),
    )
    await abrirChat()
    await escribir('hola')
    expect(await within(conversacion()).findByRole('alert')).toHaveTextContent(
      'El asistente no está disponible',
    )
  })

  it('si no se puede abrir la conversación muestra el error y reintenta', async () => {
    servidor.use(
      http.post(api('/chat/conversaciones'), () => HttpResponse.json({}, { status: 503 }), {
        once: true,
      }),
    )
    iniciarSesionDePrueba(REF)
    renderizarRuta('/asistente')
    await userEvent.click(await screen.findByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText('Asistente IA Amazónico')).toBeInTheDocument()
  })

  it('ignora eventos que no conoce', async () => {
    capturarMensajes([['otro', {}], ...EVENTOS_SALDO])
    await abrirChat()
    await escribir('hola')
    expect(await within(conversacion()).findByText(/tiene S\/ 4,850\.75/)).toBeInTheDocument()
  })
})

describe('acciones del chat: la IA prepara, el cliente autoriza', () => {
  it('bloqueo: tarjeta de acción → huella ligada a la acción → hecho', async () => {
    dispositivos.guardar(REF, DISPOSITIVO.id_dispositivo)
    await huellaSimulada.guardarClave(REF, DISPOSITIVO.clave_dispositivo_b64)
    let operacion: unknown
    let prueba: unknown
    servidor.use(
      http.post(api('/auth/biometria/desafio'), async ({ request }) => {
        operacion = ((await request.json()) as { operacion: unknown }).operacion
        return HttpResponse.json(DESAFIO)
      }),
      http.post(api('/chat/acciones/:id/confirmar'), async ({ request }) => {
        prueba = await request.json()
        return HttpResponse.json(ACCION_CONFIRMADA)
      }),
    )
    capturarMensajes(ACCION_BLOQUEO)
    await abrirChat()
    await escribir('bloquea mi tarjeta')
    expect(await screen.findByText('Requiere tu autorización')).toBeInTheDocument()
    expect(screen.getByText('Pendiente')).toBeInTheDocument()
    expect(screen.getByText('Bloqueo temporal · •••• 7890')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Autorizar con huella o código' }))
    await userEvent.click(screen.getByRole('button', { name: 'Simular huella (desarrollo)' }))
    expect(await screen.findByText(/quedó en bloqueo temporal/)).toBeInTheDocument()
    expect(screen.getByText('Hecho')).toBeInTheDocument()
    expect(operacion).toEqual({ tipo: 'accion', id_accion: 'acc-1' })
    expect(prueba).toMatchObject({ metodo: 'biometria', id_desafio: DESAFIO.id_desafio })
  })

  it('transferencia con TOTP muestra el resultado', async () => {
    servidor.use(
      http.post(api('/chat/acciones/:id/confirmar'), () =>
        HttpResponse.json({
          id_accion: 'acc-2',
          tipo: 'transferir',
          estado: 'confirmada',
          resultado: {
            monto: '50.00',
            moneda: 'PEN',
            titular_destino: 'Ana M*** R***',
            saldo_resultante: '4800.75',
          },
        }),
      ),
    )
    capturarMensajes([
      ['meta', { ...META_SALDO, intencion: 'transferir' }],
      ['token', { texto: 'Preparé una transferencia.' }],
      [
        'accion',
        {
          id_accion: 'acc-2',
          tipo: 'transferir',
          resumen: {
            monto: '50.00',
            moneda: 'PEN',
            titular_destino: 'Ana M*** R***',
            cuenta_origen: 'Cuenta Simple Soles',
            saldo_despues: '4800.75',
          },
        },
      ],
      ['done', DONE],
    ])
    await abrirChat()
    await escribir('transfiere 50 al 00219311223344012012')
    await userEvent.click(
      await screen.findByRole('button', { name: 'Autorizar con huella o código' }),
    )
    const hoja = screen.getByRole('dialog', { name: 'Autorizar operación' })
    expect(within(hoja).getByText('Ana M*** R***')).toBeInTheDocument()
    await userEvent.click(within(hoja).getByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('849201')
    await userEvent.click(within(hoja).getByRole('button', { name: 'Autorizar' }))
    expect(await screen.findByText('Transferencia realizada a Ana M*** R***.')).toBeInTheDocument()
    expect(screen.getByText('S/ 4,800.75', { selector: 'output *' })).toBeInTheDocument()
  })

  it('acción vencida (409): la tarjeta pasa a no disponible', async () => {
    servidor.use(
      http.post(api('/chat/acciones/:id/confirmar'), () =>
        HttpResponse.json(
          { detail: 'La acción venció: pídela de nuevo al asistente' },
          { status: 409 },
        ),
      ),
    )
    capturarMensajes(ACCION_BLOQUEO)
    await abrirChat()
    await escribir('bloquea mi tarjeta')
    await userEvent.click(
      await screen.findByRole('button', { name: 'Autorizar con huella o código' }),
    )
    await userEvent.click(screen.getByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('849201')
    await userEvent.click(screen.getByRole('button', { name: 'Autorizar' }))
    expect(await screen.findByText('No disponible')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar' }))
    expect(
      screen.queryByRole('button', { name: 'Autorizar con huella o código' }),
    ).not.toBeInTheDocument()
    expect(screen.getByText(/venció.*Pídela de nuevo al asistente/)).toBeInTheDocument()
  })

  it('código incorrecto (403): la acción sigue pendiente', async () => {
    servidor.use(
      http.post(api('/chat/acciones/:id/confirmar'), () =>
        HttpResponse.json({ detail: 'Código incorrecto' }, { status: 403 }),
      ),
    )
    capturarMensajes(ACCION_BLOQUEO)
    await abrirChat()
    await escribir('bloquea mi tarjeta')
    await userEvent.click(
      await screen.findByRole('button', { name: 'Autorizar con huella o código' }),
    )
    await userEvent.click(screen.getByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('000000')
    await userEvent.click(screen.getByRole('button', { name: 'Autorizar' }))
    expect(await screen.findByText('Código incorrecto')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar' }))
    expect(screen.getByText('Pendiente')).toBeInTheDocument()
  })
})

describe('derivación a un asesor', () => {
  it('muestra al asesor, sus respuestas y el cierre', async () => {
    let consultas = 0
    servidor.use(
      http.get(api('/chat/conversaciones/:id'), () => {
        consultas++
        if (consultas === 1) return HttpResponse.json(HISTORIAL_VACIO)
        const respuesta = {
          id_mensaje: 'as-1',
          rol: 'asesor',
          contenido_enmascarado: 'Hola, soy Martín.',
          intencion: null,
          confianza: null,
          fecha: '2026-10-24T20:00:00Z',
        }
        return HttpResponse.json({
          ...HISTORIAL_VACIO,
          estado: consultas >= 3 ? 'activa' : 'derivada',
          mensajes: [respuesta],
        })
      }),
    )
    capturarMensajes([
      ['meta', { ...META_SALDO, intencion: 'fuera_de_dominio', confianza: 0.5 }],
      ['token', { texto: 'Te comunico con Martín Alvarado.' }],
      ['derivar', { asesor: 'Martín Alvarado' }],
      ['done', DONE],
    ])
    await abrirChat()
    await escribir('quiero un asesor')
    expect(await screen.findByText('Te atiende Martín Alvarado')).toBeInTheDocument()
    expect(screen.getByText('Con asesor')).toBeInTheDocument()
    expect(await screen.findByText('Hola, soy Martín.', {}, { timeout: 6000 })).toBeInTheDocument()
    expect(
      await screen.findByText(
        'El asesor cerró la atención. Vuelves con el asistente.',
        {},
        {
          timeout: 6000,
        },
      ),
    ).toBeInTheDocument()
    // La respuesta del asesor se muestra una sola vez aunque el sondeo la vuelva a traer.
    expect(screen.getAllByText('Hola, soy Martín.')).toHaveLength(1)
  }, 15000)

  it('derivación sin nombre de asesor', async () => {
    capturarMensajes([
      ['token', { texto: 'Te comunico con un asesor.' }],
      ['derivar', { asesor: null }],
      ['done', DONE],
    ])
    await abrirChat()
    await escribir('asesor')
    expect(await screen.findByText('Te atiende un asesor')).toBeInTheDocument()
  })
})

describe('nueva conversación', () => {
  function conversacionesNuevas() {
    const creadas: string[] = []
    const rutas: string[] = []
    servidor.use(
      http.post(api('/chat/conversaciones'), () => {
        const id = `conv-${creadas.length + 1}`
        creadas.push(id)
        return HttpResponse.json({ ...CONVERSACION, id_conversacion: id }, { status: 201 })
      }),
      http.post(api('/chat/conversaciones/:id/mensajes'), ({ params }) => {
        rutas.push(params.id as string)
        return respuestaSse(EVENTOS_SALDO)
      }),
    )
    return { creadas, rutas }
  }

  it('aparece cuando hay mensajes y empieza de cero con otra conversación', async () => {
    const { creadas, rutas } = conversacionesNuevas()
    await abrirChat()
    expect(screen.queryByRole('button', { name: 'Nueva conversación' })).not.toBeInTheDocument()
    await escribir('¿saldo?')
    await within(conversacion()).findByText(/tiene S\/ 4,850\.75/)
    await userEvent.click(screen.getByRole('button', { name: 'Nueva conversación' }))
    expect(await screen.findByText('Asistente IA Amazónico')).toBeInTheDocument()
    expect(within(conversacion()).queryByText('¿saldo?')).not.toBeInTheDocument()
    await waitFor(() => expect(screen.getByLabelText('Escribe tu consulta')).toBeEnabled())
    await escribir('otra pregunta')
    await within(conversacion()).findByText(/tiene S\/ 4,850\.75/)
    expect(creadas).toEqual(['conv-1', 'conv-2'])
    expect(rutas).toEqual(['conv-1', 'conv-2'])
  })

  it('con la conversación derivada ofrece seguir con el asistente en otra', async () => {
    const { creadas } = conversacionesNuevas()
    servidor.use(
      http.post(api('/chat/conversaciones/:id/mensajes'), () =>
        respuestaSse([
          ['token', { texto: 'Te comunico con Martín Alvarado.' }],
          ['derivar', { asesor: 'Martín Alvarado' }],
          ['done', DONE],
        ]),
      ),
      // En el servidor la conversación sigue derivada (nadie la cerró).
      http.get(api('/chat/conversaciones/:id'), ({ params }) =>
        HttpResponse.json({
          ...HISTORIAL_VACIO,
          id_conversacion: params.id,
          estado: params.id === 'conv-1' ? 'derivada' : 'activa',
        }),
      ),
    )
    await abrirChat()
    await escribir('quiero un asesor')
    await userEvent.click(
      await screen.findByRole('button', {
        name: 'Mientras tanto, seguir con el asistente en una conversación nueva',
      }),
    )
    expect(await screen.findByText('Asistente IA Amazónico')).toBeInTheDocument()
    expect(screen.queryByText('Con asesor')).not.toBeInTheDocument()
    expect(creadas).toHaveLength(2)
  })

  it('si no se puede abrir otra conversación lo dice y se queda en la actual', async () => {
    capturarMensajes()
    await abrirChat()
    await escribir('¿saldo?')
    await within(conversacion()).findByText(/tiene S\/ 4,850\.75/)
    servidor.use(http.post(api('/chat/conversaciones'), () => HttpResponse.error()))
    await userEvent.click(screen.getByRole('button', { name: 'Nueva conversación' }))
    expect(await screen.findByText(/No se pudo abrir otra conversación/)).toBeInTheDocument()
    expect(within(conversacion()).getByText('¿saldo?')).toBeInTheDocument()
  })
})
