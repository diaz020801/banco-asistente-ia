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
}

export async function pedirRespuesta(ruta: string, opciones: Opciones = {}): Promise<Response> {
  const usaSesion = opciones.token === undefined
  const respuesta = await enviar(ruta, opciones, usaSesion ? sesion.token() : opciones.token)
  if (!respuesta.ok) {
    const error = await leerError(respuesta)
    if (error.status === 401 && usaSesion) sesion.cerrar('expirada')
    throw error
  }
  return respuesta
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
  let detalle: unknown = null
  try {
    detalle = ((await respuesta.json()) as { detail?: unknown }).detail ?? null
  } catch {
    // Sin cuerpo JSON (p. ej. un proxy): queda el mensaje genérico del código.
  }
  return new ErrorApi(respuesta.status, detalle, traceId)
}
