import { useEffect, useState, useSyncExternalStore } from 'react'
import { cerrarSesionApi } from '../api/auth'
import { pedir } from '../api/cliente'
import { sesion, type MotivoCierre } from '../api/sesion'

// F-07: aviso 60 s antes y cierre a los 5 min sin actividad (o a los 15 min del token).
export const AVISO_ANTES_S = 60
// El backend cuenta desde que procesa la petición y la app desde que recibe la respuesta:
// cerramos unos segundos antes para no mostrar como viva una sesión que ya murió.
export const MARGEN_S = 5

export function useSesionActiva(): boolean {
  return useSyncExternalStore(sesion.suscribir, () => sesion.token() !== null)
}

function useAhora(activo: boolean): number {
  const [ahora, setAhora] = useState(() => Date.now())
  useEffect(() => {
    if (!activo) return
    const id = setInterval(() => setAhora(Date.now()), 1000)
    return () => clearInterval(id)
  }, [activo])
  return ahora
}

export interface EstadoInactividad {
  restanteS: number
  aviso: boolean
  // false si lo que vence es el token de 15 min: eso no se renueva.
  renovable: boolean
}

export function calcularInactividad(ahora: number): EstadoInactividad {
  const maximoS = sesion.datos()?.inactividad_max_s ?? 300
  const porInactividad = sesion.ultimaActividad() + (maximoS - MARGEN_S) * 1000 - ahora
  const porToken = sesion.expiraEn() - MARGEN_S * 1000 - ahora
  const restanteS = Math.max(0, Math.ceil(Math.min(porInactividad, porToken) / 1000))
  return { restanteS, aviso: restanteS <= AVISO_ANTES_S, renovable: porInactividad <= porToken }
}

export function salir(motivo: MotivoCierre): void {
  // Varios componentes vigilan la inactividad: solo el primero cierra.
  if (!sesion.token()) return
  // La petición lee el token antes de que se borre la sesión.
  void cerrarSesionApi().catch(() => undefined)
  sesion.cerrar(motivo)
}

// Cualquier petición con la sesión renueva la inactividad en el backend (Redis).
export const renovarSesion = () => pedir<unknown>('/tarjetas')

export function useInactividad(): EstadoInactividad {
  useSyncExternalStore(sesion.suscribir, sesion.ultimaActividad)
  const activa = useSesionActiva()
  const estado = calcularInactividad(useAhora(activa))
  const vencida = activa && estado.restanteS === 0
  useEffect(() => {
    if (vencida) salir('inactividad')
  }, [vencida])
  return estado
}
