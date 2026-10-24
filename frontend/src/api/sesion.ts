// Sesión del cliente (RNF-03). El access_token vive solo en memoria: nunca en localStorage.
// Si la app se cierra o se recarga, hay que volver a iniciar sesión.

import type { TokenSalida } from './tipos'

export type MotivoCierre = 'salida' | 'expirada' | 'inactividad'
type Oyente = (motivo: MotivoCierre) => void

let actual: TokenSalida | null = null
// Última petición con la sesión: el backend renueva la inactividad de 5 min en cada una.
let ultimaActividad = 0
// Resumen del documento del cliente (no el documento): para hallar su dispositivo con huella.
let referencia: string | null = null
// El access_token muere a los 15 min aunque haya actividad (expira_en_s).
let expiraEn = 0
let motivoCierre: MotivoCierre | null = null
// Cambia en cada inicio de sesión: identifica a qué sesión pertenece una respuesta.
let generacion = 0
const oyentes = new Set<Oyente>()
const suscriptores = new Set<() => void>()

const avisar = () => suscriptores.forEach((s) => s())

export const sesion = {
  token(): string | null {
    return actual?.access_token ?? null
  },

  generacion(): number {
    return generacion
  },

  datos(): TokenSalida | null {
    return actual
  },

  ultimaActividad(): number {
    return ultimaActividad
  },

  expiraEn(): number {
    return expiraEn
  },

  motivoCierre(): MotivoCierre | null {
    return motivoCierre
  },

  referencia(): string | null {
    return referencia
  },

  iniciar(token: TokenSalida, ref: string | null = null): void {
    actual = token
    generacion++
    referencia = ref
    motivoCierre = null
    ultimaActividad = Date.now()
    expiraEn = ultimaActividad + token.expira_en_s * 1000
    avisar()
  },

  marcarActividad(): void {
    if (!actual) return
    ultimaActividad = Date.now()
    avisar()
  },

  cerrar(motivo: MotivoCierre): void {
    if (!actual) return
    actual = null
    referencia = null
    motivoCierre = motivo
    oyentes.forEach((oyente) => oyente(motivo))
    avisar()
  },

  alCerrar(oyente: Oyente): () => void {
    oyentes.add(oyente)
    return () => oyentes.delete(oyente)
  },

  // Para useSyncExternalStore.
  suscribir(suscriptor: () => void): () => void {
    suscriptores.add(suscriptor)
    return () => suscriptores.delete(suscriptor)
  },
}
