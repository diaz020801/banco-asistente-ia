import type { ButtonHTMLAttributes } from 'react'
import { Icono } from './Icono'

type Variante = 'primario' | 'secundario' | 'fantasma' | 'peligro'

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variante?: Variante
  icono?: string
  cargando?: boolean
  ancho?: boolean
}

const BASE =
  'inline-flex items-center justify-center gap-2 px-4 transition active:scale-[0.985] disabled:opacity-50 disabled:active:scale-100'

const ESTILOS: Record<Variante, string> = {
  // CTA naranja del DESIGN.md: 52 px de alto, radio 12 px, sombra naranja.
  primario: 'h-13 rounded-md bg-naranja text-white shadow-cta text-headline-sm font-titulo',
  secundario: 'h-11 rounded-md bg-primary-container/8 text-primary-container text-label-md',
  fantasma: 'h-11 rounded-md text-primary-container text-label-md',
  peligro: 'h-13 rounded-md bg-critico text-white text-headline-sm font-titulo',
}

function Contenido({ icono, cargando }: Pick<Props, 'icono' | 'cargando'>) {
  if (cargando) {
    return (
      <span className="size-5 animate-spin rounded-full border-2 border-current border-t-transparent" />
    )
  }
  return icono ? <Icono nombre={icono} /> : null
}

export function Boton({
  variante = 'primario',
  icono,
  cargando,
  ancho,
  disabled,
  className = '',
  children,
  type = 'button',
  ...resto
}: Props) {
  return (
    <button
      type={type}
      disabled={disabled || cargando}
      aria-busy={cargando || undefined}
      className={[BASE, ESTILOS[variante], ancho && 'w-full', className].filter(Boolean).join(' ')}
      {...resto}
    >
      <Contenido icono={icono} cargando={cargando} />
      {children}
    </button>
  )
}
