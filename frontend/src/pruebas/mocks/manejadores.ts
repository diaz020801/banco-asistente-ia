// Respuestas simuladas de la API con los esquemas reales de backend/app/schemas/.
// Cada fase agrega las rutas que usa; las pruebas sobrescriben con servidor.use(...).
import { http, HttpResponse } from 'msw'
import type {
  DesafioSalida,
  DispositivoSalida,
  EnrolamientoTotpSalida,
  LoginSalida,
  TecladoSalida,
  TokenSalida,
} from '../../api/tipos'
import { API_URL } from '../../config'

export const api = (ruta: string) => `${API_URL}${ruta}`

// Orden del teclado: la posición 0 muestra el 7, la 3 muestra el 0, etc.
export const TECLADO: TecladoSalida = {
  id_teclado: '7c9e6679-7425-40de-944b-e07fc1f90ae7',
  digitos: [7, 2, 9, 0, 4, 1, 5, 8, 3, 6],
}

export const LOGIN: LoginSalida = {
  token_mfa: 'jwt-mfa',
  metodos_mfa: ['totp'],
  requiere_enrolar_totp: false,
  expira_en_s: 120,
}

export const TOKEN: TokenSalida = {
  access_token: 'jwt-sesion',
  token_type: 'bearer',
  expira_en_s: 900,
  inactividad_max_s: 300,
}

export const ENROLAMIENTO: EnrolamientoTotpSalida = {
  otpauth_uri: 'otpauth://totp/Banco%20Amaz%C3%B3nico:cliente?secret=JBSWY3DPEHPK3PXP&issuer=Banco',
  qr_png_base64: 'iVBORw0KGgo=',
}

export const DISPOSITIVO: DispositivoSalida = {
  id_dispositivo: '0b7c3a9e-1111-4c1e-9d6e-2a3b4c5d6e7f',
  // "clave-de-prueba-32-bytes-1234567" en base64
  clave_dispositivo_b64: 'Y2xhdmUtZGUtcHJ1ZWJhLTMyLWJ5dGVzLTEyMzQ1Njc=',
}

export const DESAFIO: DesafioSalida = {
  id_desafio: '5f0c1d2e-2222-4b3a-8c9d-0e1f2a3b4c5d',
  valor: 'desafio-aleatorio',
  expira_en: '2026-10-24T20:00:00Z',
}

export const manejadores = [
  http.get(api('/health'), () => HttpResponse.json({ ok: true })),
  http.get(api('/auth/teclado'), () => HttpResponse.json(TECLADO)),
  http.post(api('/auth/login'), () => HttpResponse.json(LOGIN)),
  http.post(api('/auth/mfa/totp'), () => HttpResponse.json(TOKEN)),
  http.post(api('/auth/mfa/totp/enrolar'), () => HttpResponse.json(ENROLAMIENTO)),
  http.post(api('/auth/biometria/desafio'), () => HttpResponse.json(DESAFIO)),
  http.post(api('/auth/biometria/verificar'), () => HttpResponse.json(TOKEN)),
  http.post(api('/auth/dispositivos'), () => HttpResponse.json(DISPOSITIVO, { status: 201 })),
  http.post(api('/auth/logout'), () => new HttpResponse(null, { status: 204 })),
  http.get(api('/tarjetas'), () => HttpResponse.json([])),
]
