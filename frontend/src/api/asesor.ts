// Bandeja del asesor humano (F-08). La API exige sesión + la cabecera X-Asesor-Key.
// Limitación documentada del banco emulado: clave compartida por rol, no un usuario por asesor.

import { pedir } from './cliente'
import { sesion } from './sesion'
import type { DerivacionDetalleSalida, DerivacionSalida, MensajeSalida, Uuid } from './tipos'

// La clave vive solo en memoria (como el token) y se olvida al cerrar la sesión.
let claveAsesor: string | null = null
sesion.alCerrar(() => {
  claveAsesor = null
})

export const claveDelAsesor = {
  obtener: () => claveAsesor,
  fijar: (clave: string | null) => {
    claveAsesor = clave
  },
}

const cabeceras = (clave: string) => ({ 'X-Asesor-Key': clave })

// `automatica`: el refresco de la bandeja no cuenta como actividad (RNF-03).
export const listarDerivaciones = (clave: string, automatica = false) =>
  pedir<DerivacionDetalleSalida[]>('/asesor/derivaciones', {
    cabeceras: cabeceras(clave),
    renovarActividad: !automatica,
  })

export const responderDerivacion = (clave: string, id: Uuid, contenido: string) =>
  pedir<MensajeSalida>(`/asesor/derivaciones/${encodeURIComponent(id)}/mensajes`, {
    metodo: 'POST',
    cuerpo: { contenido },
    cabeceras: cabeceras(clave),
  })

export const cerrarDerivacion = (clave: string, id: Uuid) =>
  pedir<DerivacionSalida>(`/asesor/derivaciones/${encodeURIComponent(id)}/cerrar`, {
    metodo: 'POST',
    cabeceras: cabeceras(clave),
  })
