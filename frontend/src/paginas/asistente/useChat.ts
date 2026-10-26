import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import { crearConversacion, enviarMensaje, obtenerConversacion } from '../../api/chat'
import { mensajeParaCliente } from '../../api/errores'
import type { MensajeCrear } from '../../api/tipos'
import { prepararMensaje } from '../../lib/enmascarado'
import { estadoInicial, reducirChat, type AccionChat } from './estadoChat'

// Mientras un asesor atiende, se consulta el historial para mostrar sus respuestas.
export const SONDEO_ASESOR_MS = 4000

export const claveConversacion = ['conversacion'] as const

const SIN_DONE = 'La respuesta no se pudo completar.'

export function useChat() {
  // Una conversación por sesión: vive en la caché de TanStack Query, que se vacía al salir.
  const conversacion = useQuery({
    queryKey: claveConversacion,
    queryFn: crearConversacion,
    staleTime: Infinity,
    gcTime: Infinity,
  })
  const id = conversacion.data?.id_conversacion
  const [estado, despachar] = useReducer(reducirChat, estadoInicial)
  const [enviando, setEnviando] = useState(false)
  const control = useRef<AbortController | null>(null)
  const listo = useHistorial(id, despachar)
  useSondeoAsesor(id, estado.estadoConversacion === 'derivada' && !enviando, despachar)

  useEffect(() => () => control.current?.abort(), [])

  // Abre otra conversación con el asistente. Sirve sobre todo cuando la actual quedó derivada a
  // un asesor: esa sigue en su bandeja y el cliente puede seguir con la IA.
  const consultas = useQueryClient()
  const nueva = useMutation({
    mutationFn: crearConversacion,
    onSuccess: (creada) => {
      control.current?.abort()
      consultas.setQueryData(claveConversacion, creada)
      despachar({ tipo: 'reiniciar' })
    },
  })

  const transmitir = useCallback(
    async (idRespuesta: string, pedido: MensajeCrear) => {
      if (!id) return
      const ctrl = new AbortController()
      control.current = ctrl
      setEnviando(true)
      let error = SIN_DONE
      try {
        for await (const evento of enviarMensaje(id, pedido, ctrl.signal)) {
          despachar({ tipo: 'evento', idRespuesta, evento })
        }
      } catch (e) {
        error = mensajeParaCliente(e)
      } finally {
        // Si llegó `done` no cambia nada; si no, la respuesta queda como fallida.
        despachar({ tipo: 'cortado', idRespuesta, error })
        setEnviando(false)
      }
    },
    [id],
  )

  const enviar = useCallback(
    (texto: string) => {
      const { cuerpo, protegidos } = prepararMensaje(texto)
      if (!cuerpo.contenido || enviando) return
      const idRespuesta = crypto.randomUUID()
      despachar({
        tipo: 'enviar',
        idCliente: crypto.randomUUID(),
        idRespuesta,
        pedido: cuerpo,
        protegidos,
      })
      void transmitir(idRespuesta, cuerpo)
    },
    [enviando, transmitir],
  )

  const reintentar = useCallback(
    (idRespuesta: string, pedido: MensajeCrear) => {
      despachar({ tipo: 'reintentar', idRespuesta })
      void transmitir(idRespuesta, pedido)
    },
    [transmitir],
  )

  const actualizarAccion = useCallback(
    (idAccion: string, cambios: Partial<AccionChat>) =>
      despachar({ tipo: 'accion', idAccion, cambios }),
    [],
  )

  return {
    conversacion,
    estado,
    enviando,
    listo: listo && !!id,
    enviar,
    reintentar,
    actualizarAccion,
    nuevaConversacion: () => nueva.mutate(),
    creandoConversacion: nueva.isPending,
    errorNuevaConversacion: nueva.error,
  }
}

// Al volver a la pantalla se recupera lo conversado (texto enmascarado) desde el servidor.
function useHistorial(
  id: string | undefined,
  despachar: (a: Parameters<typeof reducirChat>[1]) => void,
) {
  const historial = useQuery({
    queryKey: ['conversacion', id, 'historial'],
    queryFn: () => obtenerConversacion(id!),
    enabled: !!id,
    staleTime: 0,
    gcTime: 0,
  })
  // Solo un historial pedido DESPUÉS de montar: al volver rápido a la pantalla, la caché todavía
  // puede tener el de la visita anterior (más corto) y se cargaría ese.
  const fresco = historial.isFetchedAfterMount && !historial.isFetching
  const cargado = useRef(false)
  useEffect(() => {
    if (!fresco || !historial.data || cargado.current) return
    cargado.current = true
    despachar({
      tipo: 'historial',
      mensajes: historial.data.mensajes,
      estado: historial.data.estado,
    })
  }, [fresco, historial.data, despachar])
  return (fresco && historial.isSuccess) || historial.isError
}

function useSondeoAsesor(
  id: string | undefined,
  activo: boolean,
  despachar: (a: Parameters<typeof reducirChat>[1]) => void,
) {
  const sondeo = useQuery({
    queryKey: ['conversacion', id, 'sondeo'],
    queryFn: () => obtenerConversacion(id!, true),
    enabled: !!id && activo,
    refetchInterval: SONDEO_ASESOR_MS,
    staleTime: 0,
  })
  useEffect(() => {
    // Solo la conversación actual: una respuesta tardía de la anterior no se aplica a la nueva.
    if (sondeo.data && sondeo.data.id_conversacion === id) {
      despachar({ tipo: 'sondeo', mensajes: sondeo.data.mensajes, estado: sondeo.data.estado })
    }
  }, [sondeo.data, id, despachar])
}
