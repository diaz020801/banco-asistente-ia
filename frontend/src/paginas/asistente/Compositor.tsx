import { useState, type FormEvent, type KeyboardEvent } from 'react'
import { Icono } from '../../componentes/ui/Icono'

const SUGERENCIAS = [
  '¿Cuánto tengo en mi cuenta?',
  'Mis últimos movimientos',
  'Quiero bloquear mi tarjeta',
  '¿Qué tasa paga el plazo fijo?',
]

const MAXIMO = 1000

interface Props {
  deshabilitado: boolean
  conSugerencias: boolean
  alEnviar: (texto: string) => void
}

export function Compositor({ deshabilitado, conSugerencias, alEnviar }: Props) {
  const [texto, setTexto] = useState('')

  const enviar = (e?: FormEvent) => {
    e?.preventDefault()
    if (!texto.trim() || deshabilitado) return
    alEnviar(texto)
    setTexto('')
  }

  // Enter envía; Shift+Enter agrega una línea.
  const teclear = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) enviar(e)
  }

  return (
    <div className="fixed inset-x-0 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] z-30 mx-auto max-w-md bg-lienzo/95 px-margen pt-2 pb-2 backdrop-blur-xl">
      {conSugerencias && (
        <ul className="mb-2 flex gap-2 overflow-x-auto pb-1" aria-label="Sugerencias">
          {SUGERENCIAS.map((s) => (
            <li key={s} className="shrink-0">
              <button
                type="button"
                disabled={deshabilitado}
                onClick={() => alEnviar(s)}
                className="rounded-full border border-divisor bg-surface-container-lowest px-3 py-1.5 text-label-md text-primary disabled:opacity-50"
              >
                {s}
              </button>
            </li>
          ))}
        </ul>
      )}
      <form onSubmit={enviar} className="flex items-end gap-2">
        <label className="flex-1">
          <span className="sr-only">Escribe tu consulta</span>
          <textarea
            rows={1}
            value={texto}
            maxLength={MAXIMO}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={teclear}
            placeholder="Escribe tu consulta o pide una operación"
            className="max-h-32 min-h-12 w-full resize-none rounded-lg border border-divisor bg-surface-container-lowest px-4 py-3 text-body-lg text-tinta outline-none focus:border-primary-container"
          />
        </label>
        <button
          type="submit"
          disabled={deshabilitado || !texto.trim()}
          className="flex size-12 shrink-0 items-center justify-center rounded-full bg-accion text-white shadow-cta disabled:opacity-40"
        >
          <Icono nombre="send" />
          <span className="sr-only">Enviar</span>
        </button>
      </form>
    </div>
  )
}
