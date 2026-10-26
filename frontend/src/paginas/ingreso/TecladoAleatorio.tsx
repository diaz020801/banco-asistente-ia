import { Icono } from '../../componentes/ui/Icono'

// Teclado numérico en el orden que manda el backend (GET /auth/teclado). La app guarda la
// POSICIÓN tocada, no el dígito: la clave nunca viaja (RNF-03, anti-keylogger).

interface Props {
  digitos: number[]
  cantidad: number
  longitud?: number
  alTocar: (posicion: number) => void
  alBorrar: () => void
  alLimpiar: () => void
  deshabilitado?: boolean
}

const TECLA =
  'h-14 rounded-md bg-surface-container-lowest font-titulo text-headline-md text-primary shadow-nivel1 transition active:scale-95 disabled:opacity-40'

export function TecladoAleatorio({
  digitos,
  cantidad,
  longitud = 6,
  alTocar,
  alBorrar,
  alLimpiar,
  deshabilitado = false,
}: Props) {
  const lleno = cantidad >= longitud
  const tecla = (posicion: number) => (
    <button
      key={posicion}
      type="button"
      className={TECLA}
      onClick={() => alTocar(posicion)}
      disabled={deshabilitado || lleno}
    >
      {digitos[posicion]}
    </button>
  )

  return (
    <div>
      <div className="mb-3 flex justify-between gap-2" aria-live="polite">
        {Array.from({ length: longitud }, (_, i) => (
          <span
            key={i}
            className={`flex h-12 flex-1 items-center justify-center rounded border-2 ${i < cantidad ? 'border-primary-fixed-dim bg-primary-fixed' : 'border-outline-variant bg-surface-container-low'}`}
          >
            {i < cantidad && <span className="size-2.5 rounded-full bg-primary" />}
          </span>
        ))}
        <span className="sr-only">
          {cantidad} de {longitud} dígitos
        </span>
      </div>
      <div className="grid grid-cols-3 gap-2 rounded-lg bg-surface-container p-2">
        {digitos.slice(0, 9).map((_, i) => tecla(i))}
        <button
          type="button"
          className="h-14 rounded-md text-label-md text-primary disabled:opacity-40"
          onClick={alLimpiar}
          disabled={deshabilitado || cantidad === 0}
        >
          Limpiar
        </button>
        {tecla(9)}
        <button
          type="button"
          className="flex h-14 items-center justify-center rounded-md text-primary disabled:opacity-40"
          onClick={alBorrar}
          disabled={deshabilitado || cantidad === 0}
        >
          <Icono nombre="backspace" />
          <span className="sr-only">Borrar</span>
        </button>
      </div>
    </div>
  )
}
