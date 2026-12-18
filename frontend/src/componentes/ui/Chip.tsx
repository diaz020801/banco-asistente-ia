import type { ReactNode } from 'react'
import { Icono } from './Icono'

// Chips de telemetría del DESIGN.md. Solo muestran datos reales del backend.
type Tono = 'mascara' | 'exito' | 'critico' | 'biometria' | 'neutro' | 'naranja'

const TONOS: Record<Tono, string> = {
  mascara: 'bg-mascara/8 border-mascara/25 text-mascara',
  exito: 'bg-exito/8 border-exito/25 text-exito',
  critico: 'bg-critico/8 border-critico/25 text-critico',
  biometria: 'bg-biometria/8 border-biometria/25 text-biometria',
  neutro: 'bg-surface-container-high border-transparent text-primary',
  naranja: 'bg-naranja/10 border-naranja/30 text-secondary',
}

interface Props {
  tono?: Tono
  icono?: string
  children: ReactNode
  className?: string
  // Las etiquetas cortas van en mayúsculas (DESIGN.md); los textos largos del chat, no.
  mayusculas?: boolean
}

export function Chip({
  tono = 'neutro',
  icono,
  children,
  className = '',
  mayusculas = true,
}: Props) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-telemetria ${mayusculas ? 'uppercase' : ''} ${TONOS[tono]} ${className}`}
    >
      {icono && <Icono nombre={icono} className="text-[14px]" />}
      {children}
    </span>
  )
}
