// Huella del dispositivo (RNF-03, sección 6.4 de CONTENIDO_BACKEND_BANCO.md).
//
// La clave del dispositivo que entrega el backend se guarda en el Keystore de Android protegida por
// la huella (@capgo/capacitor-native-biometric con BIOMETRY_CURRENT_SET): sin huella no hay clave y
// sin clave no hay firma válida. En el navegador, solo en desarrollo, la huella se simula con un
// botón y la clave queda en localStorage: nunca en el APK ni en el build de producción.

import { Capacitor } from '@capacitor/core'
import { AccessControl, NativeBiometric } from '@capgo/capacitor-native-biometric'
import { firmarDesafio, resumenSha256 } from './firma'

export type FalloHuella = 'cancelada' | 'sin_clave' | 'fallo'

export class ErrorHuella extends Error {
  readonly motivo: FalloHuella
  constructor(motivo: FalloHuella) {
    super(motivo)
    this.name = 'ErrorHuella'
    this.motivo = motivo
  }
}

export interface Huella {
  tipo: 'nativa' | 'simulada'
  disponible(): Promise<boolean>
  guardarClave(ref: string, claveB64: string): Promise<void>
  // Abre el diálogo de huella; la clave solo sale del Keystore si el dedo coincide.
  leerClave(ref: string, motivo: string): Promise<string>
  borrarClave(ref: string): Promise<void>
}

// Códigos de BiometricAuthError del plugin.
const CANCELADA = new Set([11, 15, 16, 17])
const SIN_CLAVE = 21

function traducir(error: unknown): ErrorHuella {
  const codigo = Number((error as { code?: unknown } | null)?.code)
  if (CANCELADA.has(codigo)) return new ErrorHuella('cancelada')
  if (codigo === SIN_CLAVE) return new ErrorHuella('sin_clave')
  return new ErrorHuella('fallo')
}

const claveDe = (ref: string) => `clave-dispositivo-${ref}`

export const huellaNativa: Huella = {
  tipo: 'nativa',
  async disponible() {
    try {
      return (await NativeBiometric.isAvailable({ useFallback: false })).isAvailable
    } catch {
      return false
    }
  },
  async guardarClave(ref, claveB64) {
    await NativeBiometric.setData({
      key: claveDe(ref),
      value: claveB64,
      accessControl: AccessControl.BIOMETRY_CURRENT_SET,
      title: 'Activar huella en Banco Amazónico',
      negativeButtonText: 'Cancelar',
    }).catch((e: unknown) => Promise.reject(traducir(e)))
  },
  async leerClave(ref, motivo) {
    try {
      const { value } = await NativeBiometric.getSecureData({
        key: claveDe(ref),
        title: 'Banco Amazónico',
        subtitle: motivo,
        negativeButtonText: 'Usar código TOTP',
      })
      return value
    } catch (error) {
      throw traducir(error)
    }
  },
  async borrarClave(ref) {
    await NativeBiometric.deleteData({ key: claveDe(ref) }).catch(() => undefined)
  },
}

// Solo desarrollo (sección 6.4): el botón "Simular huella" es la huella.
export const huellaSimulada: Huella = {
  tipo: 'simulada',
  disponible: async () => true,
  async guardarClave(ref, claveB64) {
    localStorage.setItem(`banco.dev.${claveDe(ref)}`, claveB64)
  },
  async leerClave(ref) {
    const clave = localStorage.getItem(`banco.dev.${claveDe(ref)}`)
    if (!clave) throw new ErrorHuella('sin_clave')
    return clave
  },
  async borrarClave(ref) {
    localStorage.removeItem(`banco.dev.${claveDe(ref)}`)
  },
}

export function obtenerHuella(
  esNativa = Capacitor.isNativePlatform(),
  esDev = import.meta.env.DEV,
) {
  if (esNativa) return huellaNativa
  return esDev ? huellaSimulada : null
}

export async function firmarConHuella(
  huella: Huella,
  ref: string,
  valor: string,
  motivo: string,
): Promise<string> {
  return firmarDesafio(await huella.leerClave(ref, motivo), valor)
}

// ---------------------------------------------------------------- dispositivo registrado
// Qué dispositivo (id, no secreto) registró cada cliente en este celular. Se indexa por un
// resumen del documento: el documento en claro no se guarda.

export async function referenciaCliente(tipoDocumento: string, documento: string) {
  return (await resumenSha256(`${tipoDocumento}:${documento}`)).slice(0, 32)
}

const CLAVE_DISPOSITIVO = (ref: string) => `banco.dispositivo.${ref}`

export const dispositivos = {
  obtener(ref: string): string | null {
    try {
      return localStorage.getItem(CLAVE_DISPOSITIVO(ref))
    } catch {
      return null
    }
  },
  guardar(ref: string, idDispositivo: string): void {
    localStorage.setItem(CLAVE_DISPOSITIVO(ref), idDispositivo)
  },
  olvidar(ref: string): void {
    localStorage.removeItem(CLAVE_DISPOSITIVO(ref))
  },
}
