// Cliente HTTP de la API. Pone el Bearer, traduce los errores a ErrorApi y, ante un 401 con la
// sesión, la cierra para volver al login (RNF-03).

import { API_URL } from '../config'
import { ErrorApi, SIN_CONEXION } from './errores'
import { sesion } from './sesion'

export interface Opciones {
  metodo?: 'GET' | 'POST'
  cuerpo?: unknown
  // undefined: el token de la sesión. string: otro token (p. ej. token_mfa). null: sin token.
  token?: string | null
  cabeceras?: Record<string, string>
  senal?: AbortSignal
  // false en peticiones automáticas (sondeo): no cuentan como actividad del cliente (RNF-03).
  renovarActividad?: boolean
}

export async function pedirRespuesta(ruta: string, opciones: Opciones = {}): Promise<Response> {
  const tokenSesion = opciones.token === undefined ? sesion.token() : null
  const esDeLaSesionActual = vigilarSesion(tokenSesion)
  const respuesta = await enviar(ruta, opciones, tokenSesion ?? opciones.token)
  const deLaSesionActual = esDeLaSesionActual()
  // Toda respuesta autenticada que no sea 401 pasó por usuario_actual y renovó la inactividad.
  const esActividad = opciones.renovarActividad !== false && respuesta.status !== 401
  if (deLaSesionActual && esActividad) sesion.marcarActividad()
  if (!respuesta.ok) {
    const error = await leerError(respuesta)
    if (error.status === 401 && deLaSesionActual) sesion.cerrar('expirada')
    throw error
  }
  return respuesta
}

// Una respuesta tardía de una sesión anterior no debe renovar ni cerrar la sesión nueva.
function vigilarSesion(tokenSesion: string | null): () => boolean {
  const generacion = sesion.generacion()
  return () => tokenSesion !== null && sesion.token() !== null && generacion === sesion.generacion()
}

function armarCabeceras(opciones: Opciones, token: string | null | undefined) {
  const cabeceras: Record<string, string> = { ...opciones.cabeceras }
  if (token) cabeceras.Authorization = `Bearer ${token}`
  if (opciones.cuerpo !== undefined) cabeceras['Content-Type'] = 'application/json'
  return cabeceras
}

async function enviar(ruta: string, opciones: Opciones, token: string | null | undefined) {
  try {
    return await fetch(`${API_URL}${ruta}`, {
      method: opciones.metodo ?? 'GET',
      headers: armarCabeceras(opciones, token),
      body: opciones.cuerpo === undefined ? undefined : JSON.stringify(opciones.cuerpo),
      signal: opciones.senal,
    })
  } catch (error) {
    if (opciones.senal?.aborted) throw error
    throw new ErrorApi(SIN_CONEXION, null)
  }
}

export async function pedir<T>(ruta: string, opciones: Opciones = {}): Promise<T> {
  const respuesta = await pedirRespuesta(ruta, opciones)
  if (respuesta.status === 204) return undefined as T
  return (await respuesta.json()) as T
}

async function leerError(respuesta: Response): Promise<ErrorApi> {
  const traceId = respuesta.headers.get('X-Trace-Id')
  let cuerpo: Record<string, unknown> = {}
  try {
    cuerpo = ((await respuesta.json()) as Record<string, unknown> | null) ?? {}
  } catch {
    // Sin cuerpo JSON (p. ej. un proxy): queda el mensaje genérico del código.
  }
  return new ErrorApi(respuesta.status, cuerpo.detail ?? null, traceId, cuerpo)
}
