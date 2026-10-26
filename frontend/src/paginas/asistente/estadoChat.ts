// Estado de la conversación como reducer puro: cada evento del stream (meta, token, accion,
// derivar, done) transforma la lista de mensajes de forma predecible y fácil de probar.

import {
  leerResumen,
  type DatosAccion,
  type DatosDone,
  type DatosMeta,
  type EventoChat,
  type ResumenAccion,
} from '../../api/chat'
import type { EstadoConversacion, MensajeCrear, MensajeSalida } from '../../api/tipos'
import type { DatoProtegido } from '../../lib/enmascarado'

export interface AccionChat {
  datos: DatosAccion
  resumen: ResumenAccion
  estado: 'pendiente' | 'confirmada' | 'no_disponible'
  resultado?: Record<string, unknown>
  aviso?: string
}

export type MensajeChat =
  | {
      id: string
      rol: 'cliente'
      // Lo que salió del celular: el texto YA enmascarado (capa 1).
      texto: string
      protegidos: DatoProtegido[]
    }
  | {
      id: string
      rol: 'asistente'
      texto: string
      estado: 'escribiendo' | 'lista' | 'fallida'
      meta?: DatosMeta
      done?: DatosDone
      accion?: AccionChat
      asesor?: string | null
      // Para reintentar si el stream se cortó antes de `done`.
      pedido?: MensajeCrear
      error?: string
    }
  | { id: string; rol: 'asesor'; texto: string }
  | { id: string; rol: 'aviso'; texto: string }

export interface EstadoChat {
  mensajes: MensajeChat[]
  estadoConversacion: EstadoConversacion
  // Ids del servidor ya mostrados (historial y mensajes del asesor).
  vistos: string[]
}

export type AccionReducer =
  | { tipo: 'historial'; mensajes: MensajeSalida[]; estado: EstadoConversacion }
  | {
      tipo: 'enviar'
      idCliente: string
      idRespuesta: string
      pedido: MensajeCrear
      protegidos: DatoProtegido[]
    }
  | { tipo: 'reintentar'; idRespuesta: string }
  | { tipo: 'evento'; idRespuesta: string; evento: EventoChat }
  | { tipo: 'cortado'; idRespuesta: string; error: string }
  | { tipo: 'accion'; idAccion: string; cambios: Partial<AccionChat> }
  | { tipo: 'sondeo'; mensajes: MensajeSalida[]; estado: EstadoConversacion }
  // Conversación nueva: la anterior (por ejemplo, derivada a un asesor) queda en el servidor.
  | { tipo: 'reiniciar' }

export const estadoInicial: EstadoChat = { mensajes: [], estadoConversacion: 'activa', vistos: [] }

function desdeServidor(m: MensajeSalida): MensajeChat {
  if (m.rol === 'cliente') {
    return { id: m.id_mensaje, rol: 'cliente', texto: m.contenido_enmascarado, protegidos: [] }
  }
  if (m.rol === 'asesor') return { id: m.id_mensaje, rol: 'asesor', texto: m.contenido_enmascarado }
  return { id: m.id_mensaje, rol: 'asistente', texto: m.contenido_enmascarado, estado: 'lista' }
}

function actualizarRespuesta(
  estado: EstadoChat,
  id: string,
  cambio: (m: Extract<MensajeChat, { rol: 'asistente' }>) => Partial<MensajeChat>,
): EstadoChat {
  return {
    ...estado,
    mensajes: estado.mensajes.map((m) =>
      m.id === id && m.rol === 'asistente' ? ({ ...m, ...cambio(m) } as MensajeChat) : m,
    ),
  }
}

function aplicarEvento(estado: EstadoChat, id: string, evento: EventoChat): EstadoChat {
  switch (evento.tipo) {
    case 'meta':
      return actualizarRespuesta(estado, id, () => ({ meta: evento.datos }))
    case 'token':
      return actualizarRespuesta(estado, id, (m) => ({ texto: m.texto + evento.datos.texto }))
    case 'accion':
      return actualizarRespuesta(estado, id, () => ({
        accion: { datos: evento.datos, resumen: leerResumen(evento.datos), estado: 'pendiente' },
      }))
    case 'derivar':
      return {
        ...actualizarRespuesta(estado, id, () => ({ asesor: evento.datos.asesor })),
        estadoConversacion: 'derivada',
      }
    case 'done':
      return actualizarRespuesta(estado, id, () => ({
        done: evento.datos,
        estado: 'lista',
        pedido: undefined,
      }))
  }
}

// Mensajes nuevos del asesor (o el cierre de la derivación) mientras la conversación está derivada.
function aplicarSondeo(estado: EstadoChat, mensajes: MensajeSalida[], nuevo: EstadoConversacion) {
  const delAsesor = mensajes.filter(
    (m) => m.rol === 'asesor' && !estado.vistos.includes(m.id_mensaje),
  )
  const cerrada = estado.estadoConversacion === 'derivada' && nuevo !== 'derivada'
  const aviso: MensajeChat[] = cerrada
    ? [
        {
          id: `aviso-${mensajes.length}`,
          rol: 'aviso',
          texto: 'El asesor cerró la atención. Vuelves con el asistente.',
        },
      ]
    : []
  return {
    mensajes: [...estado.mensajes, ...delAsesor.map(desdeServidor), ...aviso],
    estadoConversacion: nuevo,
    vistos: [...estado.vistos, ...delAsesor.map((m) => m.id_mensaje)],
  }
}

export function reducirChat(estado: EstadoChat, accion: AccionReducer): EstadoChat {
  switch (accion.tipo) {
    case 'historial':
      return {
        mensajes: accion.mensajes.map(desdeServidor),
        estadoConversacion: accion.estado,
        vistos: accion.mensajes.map((m) => m.id_mensaje),
      }
    case 'enviar':
      return {
        ...estado,
        mensajes: [
          ...estado.mensajes,
          {
            id: accion.idCliente,
            rol: 'cliente',
            texto: accion.pedido.contenido,
            protegidos: accion.protegidos,
          },
          {
            id: accion.idRespuesta,
            rol: 'asistente',
            texto: '',
            estado: 'escribiendo',
            pedido: accion.pedido,
          },
        ],
      }
    case 'reintentar':
      return actualizarRespuesta(estado, accion.idRespuesta, () => ({
        texto: '',
        estado: 'escribiendo',
        meta: undefined,
        accion: undefined,
        error: undefined,
      }))
    case 'evento':
      return aplicarEvento(estado, accion.idRespuesta, accion.evento)
    case 'cortado':
      return actualizarRespuesta(estado, accion.idRespuesta, (m) =>
        m.estado === 'escribiendo' ? { estado: 'fallida', error: accion.error } : {},
      )
    case 'accion':
      return {
        ...estado,
        mensajes: estado.mensajes.map((m) =>
          m.rol === 'asistente' && m.accion?.datos.id_accion === accion.idAccion
            ? { ...m, accion: { ...m.accion, ...accion.cambios } }
            : m,
        ),
      }
    case 'sondeo':
      return aplicarSondeo(estado, accion.mensajes, accion.estado)
    case 'reiniciar':
      return estadoInicial
  }
}
