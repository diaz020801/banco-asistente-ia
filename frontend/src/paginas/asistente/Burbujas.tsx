import type { ReactNode } from 'react'
import { Boton } from '../../componentes/ui/Boton'
import { Chip } from '../../componentes/ui/Chip'
import { Icono } from '../../componentes/ui/Icono'
import type { DatoProtegido } from '../../lib/enmascarado'
import type { MensajeChat } from './estadoChat'

type MensajeAsistente = Extract<MensajeChat, { rol: 'asistente' }>

const NOMBRE_TIPO: Record<DatoProtegido['tipo'], string> = {
  CCI: 'CCI',
  CUENTA: 'cuenta',
  TARJETA: 'tarjeta',
  CORREO: 'correo',
  TELEFONO: 'teléfono',
  DNI: 'DNI',
  DOCUMENTO: 'documento',
  NUMERO: 'número',
}

// "[CCI_1]" se muestra como una pastilla: así se ve qué salió enmascarado del celular.
export function TextoConMarcadores({ texto, oscuro = false }: { texto: string; oscuro?: boolean }) {
  return (
    <>
      {texto.split(/(\[[A-Z]+_\d+\])/).map((parte, i) =>
        /^\[[A-Z]+_\d+\]$/.test(parte) ? (
          <span
            key={i}
            className={`mx-0.5 rounded px-1 font-mono text-[0.85em] ${oscuro ? 'bg-white/20 text-white' : 'bg-mascara/15 text-mascara'}`}
          >
            {parte}
          </span>
        ) : (
          parte
        ),
      )}
    </>
  )
}

export function BurbujaCliente({
  texto,
  protegidos,
}: {
  texto: string
  protegidos: DatoProtegido[]
}) {
  return (
    <li className="flex flex-col items-end gap-1.5">
      <p className="max-w-[85%] rounded-lg rounded-br-sm bg-primary-container px-4 py-3 text-body-lg whitespace-pre-wrap text-white">
        <TextoConMarcadores texto={texto} oscuro />
      </p>
      {protegidos.length > 0 && (
        <Chip tono="mascara" icono="shield" mayusculas={false}>
          Capa 1: {protegidos.map((p) => NOMBRE_TIPO[p.tipo]).join(', ')}{' '}
          {protegidos.length > 1 ? 'enmascarados' : 'enmascarado'} en el celular
        </Chip>
      )}
    </li>
  )
}

function Avatar({ icono, tono }: { icono: string; tono: string }) {
  return (
    <span className={`flex size-8 shrink-0 items-center justify-center rounded-full ${tono}`}>
      <Icono nombre={icono} className="text-[18px]" />
    </span>
  )
}

interface PropsAsistente {
  mensaje: MensajeAsistente
  alReintentar: () => void
  children?: ReactNode
}

export function BurbujaAsistente({ mensaje: m, alReintentar, children }: PropsAsistente) {
  return (
    <li className="flex gap-2">
      <Avatar icono="smart_toy" tono="bg-primary-container text-white" />
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <div
          className="rounded-lg rounded-tl-sm border-l-2 border-naranja bg-burbuja-ia px-4 py-3 text-body-lg whitespace-pre-wrap text-tinta"
          aria-live={m.estado === 'escribiendo' ? 'polite' : undefined}
        >
          {m.texto ? <TextoConMarcadores texto={m.texto} /> : <Escribiendo />}
          {m.estado === 'escribiendo' && m.texto && (
            <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse bg-accion align-middle" />
          )}
        </div>
        {children}
        {m.estado === 'fallida' && (
          <div
            role="alert"
            className="flex items-center justify-between gap-2 rounded bg-error-container px-3 py-2"
          >
            <span className="text-body-sm text-on-error-container">{m.error}</span>
            {m.pedido && (
              <Boton variante="fantasma" icono="refresh" onClick={alReintentar}>
                Reintentar
              </Boton>
            )}
          </div>
        )}
        <Telemetria mensaje={m} />
      </div>
    </li>
  )
}

function Escribiendo() {
  return (
    <span className="flex gap-1 py-1">
      <span className="sr-only">El asistente está escribiendo</span>
      {[0, 150, 300].map((retraso) => (
        <span
          key={retraso}
          className="size-2 animate-bounce rounded-full bg-outline"
          style={{ animationDelay: `${retraso}ms` }}
        />
      ))}
    </span>
  )
}

// Datos reales de la respuesta: intención y confianza (meta), origen, tiempos y fuentes (done).
function Telemetria({ mensaje: m }: { mensaje: MensajeAsistente }) {
  if (!m.meta && !m.done) return null
  return (
    <div className="flex flex-wrap gap-1.5">
      {m.meta && (
        <Chip tono="neutro" icono="psychology" mayusculas={false}>
          {m.meta.intencion} · {Math.round(m.meta.confianza * 100)} %
        </Chip>
      )}
      {m.done && (
        <Chip tono="exito" icono="bolt" mayusculas={false}>
          {m.done.origen} · primer fragmento {m.done.ttft_ms} ms · total {m.done.latencia_ms} ms
        </Chip>
      )}
      {m.done?.fuentes.map((f) => (
        <Chip key={f} tono="naranja" icono="description" mayusculas={false}>
          Fuente: {f}
        </Chip>
      ))}
    </div>
  )
}

export function TarjetaDerivacion({
  asesor,
  alNuevaConversacion,
}: {
  asesor: string | null | undefined
  // Solo mientras la conversación sigue derivada.
  alNuevaConversacion?: () => void
}) {
  return (
    <div className="flex items-center gap-3 rounded-lg border border-naranja/30 bg-naranja/8 p-3">
      <Avatar icono="support_agent" tono="bg-accion text-white" />
      <div className="flex flex-col">
        <span className="font-titulo text-headline-sm text-primary">
          {asesor ? `Te atiende ${asesor}` : 'Te atiende un asesor'}
        </span>
        <span className="text-body-sm text-on-surface-variant">
          Sus respuestas aparecerán en esta conversación.
        </span>
        {alNuevaConversacion && (
          <button
            type="button"
            onClick={alNuevaConversacion}
            className="mt-1 self-start text-label-md text-primary-container underline"
          >
            Mientras tanto, seguir con el asistente en una conversación nueva
          </button>
        )}
      </div>
    </div>
  )
}

export function BurbujaAsesor({ texto }: { texto: string }) {
  return (
    <li className="flex gap-2">
      <Avatar icono="support_agent" tono="bg-accion text-white" />
      <div className="flex flex-col gap-1">
        <span className="text-label-sm text-secondary">Asesor</span>
        <p className="rounded-lg rounded-tl-sm bg-secondary-fixed px-4 py-3 text-body-lg whitespace-pre-wrap text-tinta">
          <TextoConMarcadores texto={texto} />
        </p>
      </div>
    </li>
  )
}

export function Aviso({ texto }: { texto: string }) {
  return (
    <li className="self-center rounded-full bg-surface-container px-3 py-1 text-body-sm text-on-surface-variant">
      {texto}
    </li>
  )
}
