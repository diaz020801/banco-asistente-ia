// Respuestas simuladas de la API con los esquemas reales de backend/app/schemas/.
// Cada fase agrega las rutas que usa; las pruebas sobrescriben con servidor.use(...).
import { http, HttpResponse } from 'msw'
import { API_URL } from '../../config'

export const api = (ruta: string) => `${API_URL}${ruta}`

export const manejadores = [http.get(api('/health'), () => HttpResponse.json({ ok: true }))]
