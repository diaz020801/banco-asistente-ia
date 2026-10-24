// Sesión del cliente (RNF-03). El access_token vive solo en memoria: nunca en localStorage.
// Si la app se cierra o se recarga, hay que volver a iniciar sesión.

import type { TokenSalida } from './tipos'

export type MotivoCierre = 'salida' | 'expirada' | 'inactividad'
type Oyente = (motivo: MotivoCierre) => void

let actual: TokenSalida | null = null
const oyentes = new Set<Oyente>()

export const sesion = {
  token(): string | null {
    return actual?.access_token ?? null
  },

  datos(): TokenSalida | null {
    return actual
  },

  iniciar(token: TokenSalida): void {
    actual = token
  },

  cerrar(motivo: MotivoCierre): void {
    if (!actual) return
    actual = null
    oyentes.forEach((oyente) => oyente(motivo))
  },

  alCerrar(oyente: Oyente): () => void {
    oyentes.add(oyente)
    return () => oyentes.delete(oyente)
  },
}
