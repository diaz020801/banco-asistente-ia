// Errores de la API con el formato del backend: { "detail": "mensaje" } (en 422, una lista).
// Sección 6 de docs/guia_frontend.md.

export const SIN_CONEXION = 0

interface ErrorPydantic {
  loc?: (string | number)[]
  msg?: string
}

export class ErrorApi extends Error {
  readonly status: number
  readonly detalle: unknown
  readonly traceId: string | null
  // Cuerpo completo: algunos errores traen más que `detail` (409 con `id_transferencia`).
  readonly cuerpo: Record<string, unknown>

  constructor(
    status: number,
    detalle: unknown,
    traceId: string | null = null,
    cuerpo: Record<string, unknown> = {},
  ) {
    super(textoDelDetalle(detalle) ?? `Error ${status}`)
    this.name = 'ErrorApi'
    this.status = status
    this.detalle = detalle
    this.traceId = traceId
    this.cuerpo = cuerpo
  }
}

function textoDelDetalle(detalle: unknown): string | null {
  if (typeof detalle === 'string') return detalle
  if (Array.isArray(detalle)) {
    const mensajes = (detalle as ErrorPydantic[]).map((e) => e.msg).filter(Boolean)
    return mensajes.length ? mensajes.join('; ') : null
  }
  return null
}

const GENERICOS: Record<number, string> = {
  [SIN_CONEXION]: 'No se pudo conectar con el banco. Revisa tu conexión e inténtalo otra vez.',
  401: 'Tu sesión terminó. Vuelve a ingresar.',
  404: 'No encontramos lo que buscabas.',
  422: 'Revisa los datos ingresados.',
  429: 'Demasiados intentos. Espera un minuto e inténtalo otra vez.',
  503: 'El asistente no está disponible en este momento.',
}

// Lo que la app muestra al cliente. 400, 403 y 409 traen un `detail` pensado para mostrarse.
export function mensajeParaCliente(error: unknown): string {
  if (!(error instanceof ErrorApi)) return 'Ocurrió un error inesperado.'
  const detalle = textoDelDetalle(error.detalle)
  if ([400, 403, 409].includes(error.status) && detalle) return detalle
  return GENERICOS[error.status] ?? 'Ocurrió un error inesperado. Inténtalo otra vez.'
}
