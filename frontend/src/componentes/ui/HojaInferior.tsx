import { useEffect, useId, useRef, type MouseEvent, type ReactNode } from 'react'
import { Icono } from './Icono'

// Hoja inferior (nivel 3 del DESIGN.md): fondo con desenfoque y esquinas de 24 px.
// Se usa para la confirmación con huella o TOTP y para el aviso de inactividad.
// <dialog> con showModal(): el navegador atrapa el foco y deja el resto de la página inerte.

interface Props {
  abierta: boolean
  titulo: string
  alCerrar?: () => void
  children: ReactNode
}

export function HojaInferior({ abierta, titulo, alCerrar, children }: Props) {
  const idTitulo = useId()
  const dialogo = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const el = dialogo.current
    if (!abierta || !el) return
    const anterior = document.activeElement as HTMLElement | null
    abrir(el)
    const alTeclear = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && alCerrar) alCerrar()
    }
    document.addEventListener('keydown', alTeclear)
    return () => {
      document.removeEventListener('keydown', alTeclear)
      anterior?.focus()
    }
  }, [abierta, alCerrar])

  if (!abierta) return null

  // Un clic en el propio <dialog> (no en su contenido) es un clic en el fondo.
  const tocarFondo = (e: MouseEvent) => {
    if (e.target === e.currentTarget) alCerrar?.()
  }

  return (
    // El clic en el fondo es un atajo del mouse; con teclado se cierra con Escape.
    // oxlint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-noninteractive-element-interactions
    <dialog
      ref={dialogo}
      aria-modal="true"
      aria-labelledby={idTitulo}
      tabIndex={-1}
      onCancel={(e) => e.preventDefault()}
      onClick={tocarFondo}
      className="fixed inset-x-0 top-auto bottom-0 m-0 mx-auto max-h-[90dvh] w-full max-w-md overflow-y-auto rounded-t-xl border-0 bg-surface-container-lowest p-0 text-tinta shadow-nivel3 outline-none backdrop:bg-tinta/65 backdrop:backdrop-blur-sm"
    >
      <div className="p-5 pb-8 pb-segura">
        <div className="mx-auto mb-3 h-1 w-10 rounded-full bg-outline-variant" aria-hidden />
        <div className="mb-4 flex items-start justify-between gap-3">
          <h2 id={idTitulo} className="font-titulo text-headline-sm text-primary">
            {titulo}
          </h2>
          {alCerrar && (
            <button
              type="button"
              onClick={alCerrar}
              className="-m-2 rounded-full p-2 text-on-surface-variant"
            >
              <Icono nombre="close" />
              <span className="sr-only">Cerrar</span>
            </button>
          )}
        </div>
        {children}
      </div>
    </dialog>
  )
}

function abrir(el: HTMLDialogElement) {
  if (el.open) return
  // jsdom (pruebas) no implementa showModal: basta con abrirlo.
  if (typeof el.showModal === 'function') el.showModal()
  else el.setAttribute('open', '')
  el.focus()
}
