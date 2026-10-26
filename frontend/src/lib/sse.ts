// Lector de Server-Sent Events sobre fetch (EventSource no permite POST ni la cabecera
// Authorization). Sigue la especificación: líneas terminadas en \n, \r\n o \r; `event:` y `data:`
// se acumulan hasta una línea vacía; las líneas que empiezan con ":" son comentarios (sse-starlette
// manda ": ping" cada 15 s); varias líneas `data:` se unen con \n.

export interface EventoSse {
  evento: string
  datos: string
}

export async function* leerEventos(
  cuerpo: ReadableStream<Uint8Array>,
): AsyncGenerator<EventoSse, void, undefined> {
  // Los tipos de DOM de TS 6 declaran la entrada como BufferSource; en la práctica son Uint8Array.
  const decodificador = new TextDecoderStream() as unknown as TransformStream<Uint8Array, string>
  const lector = cuerpo.pipeThrough(decodificador).getReader()
  const acumulado = { evento: '', datos: [] as string[] }
  let resto = ''
  try {
    for (;;) {
      const { value, done } = await lector.read()
      // Un \r al final puede ser la mitad de un \r\n: se espera al siguiente trozo, salvo al cerrar.
      const lineas = (resto + (value ?? '')).split(done ? /\r\n|\r|\n/ : /\r\n|\r(?!$)|\n/)
      resto = lineas.pop() ?? ''
      for (const linea of lineas) {
        const evento = procesarLinea(linea, acumulado)
        if (evento) yield evento
      }
      if (done) break
    }
  } finally {
    lector.releaseLock()
  }
}

function procesarLinea(
  linea: string,
  acumulado: { evento: string; datos: string[] },
): EventoSse | null {
  if (linea === '') {
    const evento = acumulado.datos.length
      ? { evento: acumulado.evento || 'message', datos: acumulado.datos.join('\n') }
      : null
    acumulado.evento = ''
    acumulado.datos = []
    return evento
  }
  const [campo, valor] = separarCampo(linea)
  if (campo === 'event') acumulado.evento = valor
  else if (campo === 'data') acumulado.datos.push(valor)
  return null
}

// "data: {...}" → ['data', '{...}']; ": ping" → ['', ...] (comentario, se ignora).
function separarCampo(linea: string): [string, string] {
  const dosPuntos = linea.indexOf(':')
  if (dosPuntos === -1) return [linea, '']
  const valor = linea.slice(dosPuntos + 1)
  return [linea.slice(0, dosPuntos), valor.startsWith(' ') ? valor.slice(1) : valor]
}
