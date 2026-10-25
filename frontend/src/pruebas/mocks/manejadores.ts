// Respuestas simuladas de la API con los esquemas reales de backend/app/schemas/.
// Cada fase agrega las rutas que usa; las pruebas sobrescriben con servidor.use(...).
import { http, HttpResponse } from 'msw'
import type {
  DesafioSalida,
  DispositivoSalida,
  EnrolamientoTotpSalida,
  LoginSalida,
  Movimiento,
  PosicionSalida,
  Tarjeta,
  TecladoSalida,
  TokenSalida,
  TransferenciaSalida,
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

// Como en la semilla: la cuenta en dólares llega primero a propósito (la app pone soles primero).
export const POSICION: PosicionSalida = {
  nombres: 'Carlos',
  cuentas: [
    {
      id_cuenta: 'c-usd',
      tipo: 'ahorro',
      nombre: 'Cuenta Simple Dólares',
      moneda: 'USD',
      numero: '193-98765432-1-07',
      cci: '00219398765432100007',
      saldo: '1200.00',
    },
    {
      id_cuenta: 'c-pen',
      tipo: 'ahorro',
      nombre: 'Cuenta Simple Soles',
      moneda: 'PEN',
      numero: '193-45678912-0-35',
      cci: '00219345678912000035',
      saldo: '4850.75',
    },
  ],
}

const movimiento = (
  id: string,
  fecha: string,
  tipo: 'cargo' | 'abono',
  monto: string,
  descripcion: string,
  canal: string,
): Movimiento => ({
  id_movimiento: id,
  tipo,
  monto,
  descripcion,
  canal,
  saldo_resultante: '4850.75',
  fecha,
})

export const MOVIMIENTOS: Record<string, Movimiento[]> = {
  'c-pen': [
    movimiento('m1', '2026-10-24T19:20:00Z', 'cargo', '184.50', 'Compra Plaza Vea', 'tarjeta'),
    movimiento('m2', '2026-10-23T15:00:00Z', 'abono', '350.00', 'Pago de haberes', 'transferencia'),
    movimiento('m3', '2026-10-20T12:00:00Z', 'cargo', '85.00', 'Pago Sedapal', 'app'),
    movimiento('m4', '2026-10-19T12:00:00Z', 'cargo', '200.00', 'Retiro cajero', 'cajero'),
    movimiento('m5', '2026-10-18T12:00:00Z', 'cargo', '20.00', 'Recarga Claro', 'app'),
  ],
  'c-usd': [
    movimiento(
      'u1',
      '2026-10-22T12:00:00Z',
      'abono',
      '100.00',
      'Depósito en ventanilla',
      'agencia',
    ),
  ],
}

export const TARJETAS: Tarjeta[] = [
  { id_tarjeta: 't-1', id_cuenta: 'c-pen', ultimos4: '7890', estado: 'activa' },
  { id_tarjeta: 't-2', id_cuenta: 'c-usd', ultimos4: '1234', estado: 'bloqueo_temporal' },
]

export const CCI_ANA = '00219311223344012012'

export const TRANSFERENCIA: TransferenciaSalida = {
  id_transferencia: '9d1e2f3a-4b5c-4d6e-8f90-a1b2c3d4e5f6',
  estado: 'completada',
  monto: '10.00',
  moneda: 'PEN',
  titular_destino: 'Ana M*** R***',
  saldo_resultante: '4840.75',
  fecha: '2026-10-24T20:00:00Z',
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
  http.get(api('/tarjetas'), () => HttpResponse.json(TARJETAS)),
  http.get(api('/cuentas'), () => HttpResponse.json(POSICION)),
  http.post(api('/tarjetas/:id/bloqueo'), async ({ params, request }) => {
    const { tipo } = (await request.json()) as { tipo: Tarjeta['estado'] }
    const tarjeta = TARJETAS.find((t) => t.id_tarjeta === params.id)
    if (!tarjeta) return HttpResponse.json({ detail: 'Tarjeta no encontrada' }, { status: 404 })
    return HttpResponse.json({ ...tarjeta, estado: tipo })
  }),
  http.get(api('/transferencias/titular'), ({ request }) => {
    const cci = new URL(request.url).searchParams.get('cci')
    if (cci !== CCI_ANA)
      return HttpResponse.json({ detail: 'Cuenta no encontrada' }, { status: 404 })
    return HttpResponse.json({ cci, titular: 'Ana M*** R***' })
  }),
  http.post(api('/transferencias'), () => HttpResponse.json(TRANSFERENCIA, { status: 201 })),
  http.get(api('/cuentas/:id/movimientos'), ({ params, request }) => {
    const limite = Number(new URL(request.url).searchParams.get('limite') ?? 20)
    const lista = MOVIMIENTOS[params.id as string]
    if (!lista) return HttpResponse.json({ detail: 'Cuenta no encontrada' }, { status: 404 })
    return HttpResponse.json(lista.slice(0, limite))
  }),
]
