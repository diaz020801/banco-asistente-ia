import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { confirmarAccion } from '../../api/chat'
import { ErrorApi } from '../../api/errores'
import type { PruebaMfa } from '../../api/tipos'
import { ErrorCarga } from '../../componentes/EstadoCarga'
import { HojaConfirmacion } from '../../componentes/HojaConfirmacion'
import { Plantilla } from '../../componentes/Plantilla'
import { Chip } from '../../componentes/ui/Chip'
import { Icono } from '../../componentes/ui/Icono'
import {
  Aviso,
  BurbujaAsesor,
  BurbujaAsistente,
  BurbujaCliente,
  TarjetaDerivacion,
} from './Burbujas'
import { Compositor } from './Compositor'
import type { AccionChat, MensajeChat } from './estadoChat'
import { ResumenAccion, TarjetaAccion } from './TarjetaAccion'
import { useChat } from './useChat'

// Chat con el asistente (F-04): respuesta en streaming (RNF-01), datos personales enmascarados
// antes de salir del celular (RNF-02), operaciones confirmadas con segundo factor (RNF-03).
export function Asistente() {
  const chat = useChat()
  const consultas = useQueryClient()
  const [accionAbierta, setAccionAbierta] = useState<AccionChat | null>(null)
  const final = useRef<HTMLDivElement>(null)
  const { mensajes } = chat.estado

  // Cada cambio en la conversación (un fragmento nuevo, una tarjeta) baja hasta el final.
  useEffect(() => {
    final.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' })
    // oxlint-disable-next-line react/exhaustive-effect-dependencies
  }, [mensajes])

  // 409 (venció o ya se usó) o 400 (p. ej. saldo insuficiente): la acción ya no se puede
  // confirmar. 403 (código o firma inválidos) sí permite reintentar.
  const ejecutar = async (accion: AccionChat, prueba: PruebaMfa) => {
    try {
      return await confirmarAccion(accion.datos.id_accion, prueba)
    } catch (error) {
      if (error instanceof ErrorApi && [400, 409].includes(error.status)) {
        chat.actualizarAccion(accion.datos.id_accion, {
          estado: 'no_disponible',
          aviso: error.message,
        })
      }
      throw error
    }
  }

  return (
    <Plantilla titulo="Asistente IA">
      <CabeceraChat chat={chat} />
      {chat.conversacion.isError ? (
        <ErrorCarga
          error={chat.conversacion.error}
          reintentar={() => chat.conversacion.refetch()}
        />
      ) : (
        <ol className="flex flex-col gap-4" aria-label="Conversación">
          {mensajes.length === 0 && chat.listo && <Bienvenida />}
          {mensajes.map((m) => (
            <Mensaje
              key={m.id}
              mensaje={m}
              alReintentar={(pedido) => chat.reintentar(m.id, pedido)}
              alConfirmar={setAccionAbierta}
              alNuevaConversacion={
                chat.estado.estadoConversacion === 'derivada' ? chat.nuevaConversacion : undefined
              }
            />
          ))}
        </ol>
      )}
      <div ref={final} className="h-36 shrink-0" aria-hidden />
      <Compositor
        deshabilitado={!chat.listo || chat.enviando}
        conSugerencias={mensajes.length === 0}
        alEnviar={chat.enviar}
      />
      {accionAbierta && (
        <HojaConfirmacion
          abierta
          titulo="Autorizar operación"
          operacion={{ tipo: 'accion', id_accion: accionAbierta.datos.id_accion }}
          motivo={
            accionAbierta.datos.tipo === 'transferir'
              ? 'Autorizar la transferencia'
              : 'Autorizar el bloqueo'
          }
          textoConfirmar="Autorizar"
          ejecutar={(prueba) => ejecutar(accionAbierta, prueba)}
          alTerminar={(salida) => {
            chat.actualizarAccion(salida.id_accion, {
              estado: 'confirmada',
              resultado: salida.resultado,
            })
            setAccionAbierta(null)
            void consultas.invalidateQueries({ queryKey: ['posicion'] })
            void consultas.invalidateQueries({ queryKey: ['movimientos'] })
            void consultas.invalidateQueries({ queryKey: ['tarjetas'] })
          }}
          alCerrar={() => setAccionAbierta(null)}
        >
          <div className="rounded-md bg-surface-container-low p-4">
            <ResumenAccion accion={accionAbierta} />
          </div>
        </HojaConfirmacion>
      )}
    </Plantilla>
  )
}

function Mensaje({
  mensaje: m,
  alReintentar,
  alConfirmar,
  alNuevaConversacion,
}: {
  mensaje: MensajeChat
  alReintentar: (pedido: NonNullable<Extract<MensajeChat, { rol: 'asistente' }>['pedido']>) => void
  alConfirmar: (accion: AccionChat) => void
  alNuevaConversacion?: () => void
}) {
  switch (m.rol) {
    case 'cliente':
      return <BurbujaCliente texto={m.texto} protegidos={m.protegidos} />
    case 'asesor':
      return <BurbujaAsesor texto={m.texto} />
    case 'aviso':
      return <Aviso texto={m.texto} />
    case 'asistente':
      return (
        <BurbujaAsistente mensaje={m} alReintentar={() => m.pedido && alReintentar(m.pedido)}>
          {m.accion && (
            <TarjetaAccion accion={m.accion} alConfirmar={() => alConfirmar(m.accion!)} />
          )}
          {m.asesor !== undefined && (
            <TarjetaDerivacion asesor={m.asesor} alNuevaConversacion={alNuevaConversacion} />
          )}
        </BurbujaAsistente>
      )
  }
}

// Modelo activo (Blue-Green, RNF-04) y tiempos de la última respuesta (RNF-01): datos reales.
// Versión y color del modelo que respondió último (cambian si se activa el otro en Blue-Green).
function modeloActual(chat: ReturnType<typeof useChat>) {
  const modelo = chat.conversacion.data?.modelo
  if (!modelo) return null
  const meta = chat.estado.mensajes.findLast(
    (m): m is Extract<MensajeChat, { rol: 'asistente' }> => m.rol === 'asistente' && !!m.meta,
  )?.meta
  return {
    nombre: modelo.nombre,
    version: meta?.modelo.version ?? modelo.version,
    color: meta?.modelo.color ?? modelo.color,
  }
}

function CabeceraChat({ chat }: { chat: ReturnType<typeof useChat> }) {
  const modelo = modeloActual(chat)
  return (
    <div className="flex flex-wrap items-center gap-1.5 rounded-lg bg-surface-container px-3 py-2">
      {modelo ? (
        <Chip tono="neutro" mayusculas={false}>
          <span
            className={`size-2 rounded-full ${modelo.color === 'verde' ? 'bg-exito' : 'bg-primary-container'}`}
            aria-hidden
          />
          {modelo.nombre} {modelo.version} · {modelo.color}
        </Chip>
      ) : (
        <Chip tono="neutro">Conectando…</Chip>
      )}
      <Chip tono="mascara" icono="shield" mayusculas={false}>
        Datos personales enmascarados
      </Chip>
      {chat.estado.estadoConversacion === 'derivada' && (
        <Chip tono="naranja" icono="support_agent" mayusculas={false}>
          Con asesor
        </Chip>
      )}
      {chat.estado.mensajes.length > 0 && (
        <button
          type="button"
          onClick={chat.nuevaConversacion}
          disabled={chat.enviando || chat.creandoConversacion}
          className="ml-auto flex items-center gap-1 rounded-full px-2 py-1 text-label-md text-primary-container disabled:opacity-50"
        >
          <Icono nombre="add_comment" className="text-[18px]" />
          Nueva conversación
        </button>
      )}
      {chat.errorNuevaConversacion && (
        <p role="alert" className="w-full text-body-sm text-critico">
          No se pudo abrir otra conversación. Inténtalo otra vez.
        </p>
      )}
    </div>
  )
}

function Bienvenida() {
  return (
    <li className="flex flex-col items-center gap-2 py-6 text-center">
      <span className="flex size-14 items-center justify-center rounded-lg bg-accion text-white shadow-cta">
        <Icono nombre="smart_toy" className="text-[30px]" />
      </span>
      <h1 className="font-titulo text-headline-md text-primary">Asistente IA Amazónico</h1>
      <p className="max-w-xs text-body-md text-on-surface-variant">
        Pregúntame por tu saldo o tus movimientos, pide bloquear una tarjeta o consulta las tasas
        del banco.
      </p>
    </li>
  )
}
