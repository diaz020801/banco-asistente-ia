// Rutas de autenticación (RNF-03). Sección 2 y 3 de docs/guia_frontend.md.

import { pedir } from './cliente'
import type {
  DesafioSalida,
  DispositivoCrear,
  DispositivoSalida,
  EnrolamientoTotpSalida,
  LoginCrear,
  LoginSalida,
  Operacion,
  TecladoSalida,
  TokenSalida,
  Uuid,
} from './tipos'

export const obtenerTeclado = () => pedir<TecladoSalida>('/auth/teclado', { token: null })

export const iniciarLogin = (datos: LoginCrear) =>
  pedir<LoginSalida>('/auth/login', { metodo: 'POST', cuerpo: datos, token: null })

export const enrolarTotp = (tokenMfa: string) =>
  pedir<EnrolamientoTotpSalida>('/auth/mfa/totp/enrolar', { metodo: 'POST', token: tokenMfa })

export const verificarTotp = (tokenMfa: string, codigo: string) =>
  pedir<TokenSalida>('/auth/mfa/totp', { metodo: 'POST', cuerpo: { codigo }, token: tokenMfa })

// Login: con el token_mfa y sin operación. Step-up: con la sesión y la operación exacta.
export const pedirDesafio = (idDispositivo: Uuid, tokenMfa?: string, operacion?: Operacion) =>
  pedir<DesafioSalida>('/auth/biometria/desafio', {
    metodo: 'POST',
    cuerpo: operacion
      ? { id_dispositivo: idDispositivo, operacion }
      : { id_dispositivo: idDispositivo },
    token: tokenMfa,
  })

export const verificarBiometria = (tokenMfa: string, idDesafio: Uuid, firma: string) =>
  pedir<TokenSalida>('/auth/biometria/verificar', {
    metodo: 'POST',
    cuerpo: { id_desafio: idDesafio, firma },
    token: tokenMfa,
  })

export const registrarDispositivo = (datos: DispositivoCrear) =>
  pedir<DispositivoSalida>('/auth/dispositivos', { metodo: 'POST', cuerpo: datos })

export const cerrarSesionApi = () => pedir<void>('/auth/logout', { metodo: 'POST' })
