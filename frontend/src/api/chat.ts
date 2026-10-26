// Chat con el asistente (sección 5 de docs/guia_frontend.md). Las respuestas llegan por SSE.

import { leerEventos } from '../lib/sse'
import { pedir, pedirRespuesta } from './cliente'
import type {
  AccionSalida,
  ConversacionDetalleSalida,
  ConversacionSalida,
  Dinero,
  EstadoBloqueo,
  MensajeCrear,
  Moneda,
  PruebaMfa,
  TipoAccion,
  Uuid,
} from './tipos'

export interface DatosMeta {
  intencion: string
  confianza: number
  trace_id: string
  modelo: { color: 'azul' | 'verde'; version: string }
}

export type ResumenAccion =
  | { tipo: 'bloquear_tarjeta'; ultimos4: string; tipo_bloqueo: EstadoBloqueo }
  | {
      tipo: 'transferir'
      monto: Dinero
      moneda: Moneda
      titular_destino: string
      cuenta_origen: string
      saldo_despues: Dinero
    }

export interface DatosAccion {
  id_accion: Uuid
  tipo: TipoAccion
  resumen: Record<string, string>
}

export interface DatosDone {
  latencia_ms: number
  ttft_ms: number
  origen: 'plantilla' | 'cache' | 'llm' | 'asesor'
  fuentes: string[]
}

export type EventoChat =
  | { tipo: 'meta'; datos: DatosMeta }
  | { tipo: 'token'; datos: { texto: string } }
  | { tipo: 'accion'; datos: DatosAccion }
  | { tipo: 'derivar'; datos: { asesor: string | null } }
  | { tipo: 'done'; datos: DatosDone }

const EVENTOS = new Set(['meta', 'token', 'accion', 'derivar', 'done'])

export const crearConversacion = () =>
  pedir<ConversacionSalida>('/chat/conversaciones', { metodo: 'POST' })

// `automatica`: el sondeo mientras atiende un asesor no cuenta como actividad del cliente.
export const obtenerConversacion = (id: Uuid, automatica = false) =>
  pedir<ConversacionDetalleSalida>(`/chat/conversaciones/${encodeURIComponent(id)}`, {
    renovarActividad: !automatica,
  })

// El cuerpo es la prueba MFA tal cual (PruebaMFA en el backend).
export const confirmarAccion = (idAccion: Uuid, prueba: PruebaMfa) =>
  pedir<AccionSalida>(`/chat/acciones/${encodeURIComponent(idAccion)}/confirmar`, {
    metodo: 'POST',
    cuerpo: prueba,
  })

// Envía el mensaje (ya enmascarado) y entrega cada evento del stream en orden.
export async function* enviarMensaje(
  idConversacion: Uuid,
  cuerpo: MensajeCrear,
  senal?: AbortSignal,
): AsyncGenerator<EventoChat, void, undefined> {
  const respuesta = await pedirRespuesta(
    `/chat/conversaciones/${encodeURIComponent(idConversacion)}/mensajes`,
    { metodo: 'POST', cuerpo, senal, cabeceras: { Accept: 'text/event-stream' } },
  )
  if (!respuesta.body) return
  for await (const { evento, datos } of leerEventos(respuesta.body)) {
    // Un evento desconocido (versión nueva del backend) no rompe la conversación.
    if (EVENTOS.has(evento)) yield { tipo: evento, datos: JSON.parse(datos) } as EventoChat
  }
}

// El resumen del evento `accion` llega como diccionario; se traduce a algo tipado para mostrarlo.
export function leerResumen(accion: DatosAccion): ResumenAccion {
  const r = accion.resumen
  if (accion.tipo === 'bloquear_tarjeta') {
    return {
      tipo: 'bloquear_tarjeta',
      ultimos4: r.ultimos4 ?? '',
      tipo_bloqueo: r.tipo === 'bloqueada' ? 'bloqueada' : 'bloqueo_temporal',
    }
  }
  return {
    tipo: 'transferir',
    monto: r.monto ?? '0',
    moneda: r.moneda === 'USD' ? 'USD' : 'PEN',
    titular_destino: r.titular_destino ?? '',
    cuenta_origen: r.cuenta_origen ?? '',
    saldo_despues: r.saldo_despues ?? '0',
  }
}
