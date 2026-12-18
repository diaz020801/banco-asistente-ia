// Tipos del contrato de la API, copiados de backend/app/schemas/.
// Pydantic serializa Decimal como texto: todo el dinero llega como string ("4850.75").

export type Moneda = 'PEN' | 'USD'
export type Dinero = string
export type Uuid = string
export type FechaIso = string

// ---------------------------------------------------------------- auth

export type TipoDocumento = 'DNI' | 'CE' | 'RUC'
export type MetodoMfa = 'totp' | 'biometria'

export interface TecladoSalida {
  id_teclado: Uuid
  digitos: number[]
}

export interface LoginCrear {
  tipo_documento: TipoDocumento
  documento: string
  numero_tarjeta: string
  id_teclado: Uuid
  posiciones: number[]
}

export interface LoginSalida {
  token_mfa: string
  metodos_mfa: MetodoMfa[]
  requiere_enrolar_totp: boolean
  expira_en_s: number
}

export interface TokenSalida {
  access_token: string
  token_type: 'bearer'
  expira_en_s: number
  inactividad_max_s: number
}

export interface EnrolamientoTotpSalida {
  otpauth_uri: string
  qr_png_base64: string
}

export interface DispositivoCrear {
  nombre: string
  codigo_totp: string
}

export interface DispositivoSalida {
  id_dispositivo: Uuid
  clave_dispositivo_b64: string
}

export type EstadoBloqueo = 'bloqueo_temporal' | 'bloqueada'

export type Operacion =
  | { tipo: 'login' }
  | { tipo: 'accion'; id_accion: Uuid }
  | { tipo: 'bloqueo'; id_tarjeta: Uuid; estado: EstadoBloqueo }
  | ({ tipo: 'transferencia' } & DatosTransferencia)

export interface DesafioCrear {
  id_dispositivo: Uuid
  operacion?: Operacion
}

export interface DesafioSalida {
  id_desafio: Uuid
  valor: string
  expira_en: FechaIso
}

export type PruebaMfa =
  { metodo: 'totp'; codigo_totp: string } | { metodo: 'biometria'; id_desafio: Uuid; firma: string }

// ---------------------------------------------------------------- banco

export interface Cuenta {
  id_cuenta: Uuid
  tipo: 'ahorro' | 'corriente'
  nombre: string
  moneda: Moneda
  numero: string
  cci: string
  saldo: Dinero
}

export interface PosicionSalida {
  nombres: string
  cuentas: Cuenta[]
}

export interface Movimiento {
  id_movimiento: Uuid
  tipo: 'cargo' | 'abono'
  monto: Dinero
  descripcion: string
  canal: string
  saldo_resultante: Dinero
  fecha: FechaIso
}

export type EstadoTarjeta = 'activa' | EstadoBloqueo

export interface Tarjeta {
  id_tarjeta: Uuid
  id_cuenta: Uuid
  ultimos4: string
  estado: EstadoTarjeta
}

export interface TitularSalida {
  cci: string
  titular: string
}

export type DestinoTransferencia =
  { cci_destino: string; cuenta_destino?: never } | { cuenta_destino: string; cci_destino?: never }

export type DatosTransferencia = DestinoTransferencia & {
  id_cuenta_origen: Uuid
  monto: Dinero
  moneda: Moneda
}

export interface TransferenciaSalida {
  id_transferencia: Uuid
  estado: 'pendiente' | 'completada' | 'rechazada'
  monto: Dinero
  moneda: Moneda
  titular_destino: string
  saldo_resultante: Dinero
  fecha: FechaIso
}

// ---------------------------------------------------------------- chat

export interface ModeloResumen {
  nombre: string
  version: string
  color: 'azul' | 'verde'
}

export type EstadoConversacion = 'activa' | 'derivada' | 'cerrada'

export interface ConversacionSalida {
  id_conversacion: Uuid
  estado: EstadoConversacion
  modelo: ModeloResumen
}

export interface MensajeCrear {
  contenido: string
  entidades?: Record<string, string>
}

export interface MensajeSalida {
  id_mensaje: Uuid
  rol: 'cliente' | 'asistente' | 'asesor'
  contenido_enmascarado: string
  intencion: string | null
  confianza: string | null
  fecha: FechaIso
}

export interface ConversacionDetalleSalida extends ConversacionSalida {
  mensajes: MensajeSalida[]
}

export type TipoAccion = 'transferir' | 'bloquear_tarjeta'

export interface AccionSalida {
  id_accion: Uuid
  tipo: TipoAccion
  estado: 'pendiente' | 'confirmada' | 'rechazada' | 'expirada'
  resultado: Record<string, unknown>
}

// ---------------------------------------------------------------- asesor

export interface DerivacionSalida {
  id_derivacion: Uuid
  id_conversacion: Uuid
  motivo: string
  estado: 'pendiente' | 'atendida' | 'cerrada'
  fecha: FechaIso
}

export interface DerivacionDetalleSalida extends DerivacionSalida {
  mensajes: MensajeSalida[]
}
