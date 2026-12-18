import { describe, expect, it } from 'vitest'
import { leerEventos, type EventoSse } from './sse'

function flujo(trozos: string[]): ReadableStream<Uint8Array> {
  const codificador = new TextEncoder()
  return new ReadableStream({
    start(control) {
      for (const t of trozos) control.enqueue(codificador.encode(t))
      control.close()
    },
  })
}

async function todos(trozos: string[]): Promise<EventoSse[]> {
  const eventos: EventoSse[] = []
  for await (const e of leerEventos(flujo(trozos))) eventos.push(e)
  return eventos
}

// Lo que manda sse-starlette: \r\n entre líneas y una línea vacía entre eventos.
const RESPUESTA =
  'event: meta\r\ndata: {"intencion":"consultar_saldo"}\r\n\r\n' +
  ': ping - 2026-10-24 20:00:00\r\n\r\n' +
  'event: token\r\ndata: {"texto":"Tu saldo"}\r\n\r\n' +
  'event: done\r\ndata: {"ttft_ms":120}\r\n\r\n'

describe('leerEventos', () => {
  it('lee los eventos de sse-starlette e ignora los pings', async () => {
    expect(await todos([RESPUESTA])).toEqual([
      { evento: 'meta', datos: '{"intencion":"consultar_saldo"}' },
      { evento: 'token', datos: '{"texto":"Tu saldo"}' },
      { evento: 'done', datos: '{"ttft_ms":120}' },
    ])
  })

  it('da lo mismo cómo lleguen partidos los bytes (incluso \\r y \\n separados)', async () => {
    const esperado = await todos([RESPUESTA])
    for (const tamano of [1, 2, 3, 7, 13]) {
      const trozos = RESPUESTA.match(new RegExp(`[\\s\\S]{1,${tamano}}`, 'g'))!
      expect(await todos(trozos)).toEqual(esperado)
    }
  })

  it('caracteres de varios bytes partidos entre trozos (tildes, ñ)', async () => {
    const bytes = new TextEncoder().encode('event: token\ndata: {"texto":"señor, ¿cuánto?"}\n\n')
    const cuerpo = new ReadableStream<Uint8Array>({
      start(control) {
        for (const b of bytes) control.enqueue(new Uint8Array([b]))
        control.close()
      },
    })
    const eventos: EventoSse[] = []
    for await (const e of leerEventos(cuerpo)) eventos.push(e)
    expect(eventos).toEqual([{ evento: 'token', datos: '{"texto":"señor, ¿cuánto?"}' }])
  })

  it('une varias líneas data con \\n y sin evento usa "message"', async () => {
    expect(await todos(['data: uno\ndata: dos\n\n'])).toEqual([
      { evento: 'message', datos: 'uno\ndos' },
    ])
  })

  it('acepta finales de línea \\r solos', async () => {
    expect(await todos(['event: token\rdata: x\r\r'])).toEqual([{ evento: 'token', datos: 'x' }])
  })

  it('"data:" sin espacio y campos desconocidos', async () => {
    expect(await todos(['id: 1\nretry: 10\nevent: done\ndata:{}\n\n'])).toEqual([
      { evento: 'done', datos: '{}' },
    ])
  })

  it('un evento sin línea vacía final (conexión cortada) no se entrega', async () => {
    expect(await todos(['event: token\ndata: {"texto":"a"}\n\nevent: done\ndata: {}'])).toEqual([
      { evento: 'token', datos: '{"texto":"a"}' },
    ])
  })

  it('bloques sin data no generan eventos', async () => {
    expect(await todos(['event: meta\n\n\n'])).toEqual([])
  })
})
