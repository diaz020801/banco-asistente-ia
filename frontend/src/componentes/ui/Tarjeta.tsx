import type { HTMLAttributes } from 'react'

// Nivel 1 del DESIGN.md: blanco, borde finísimo y sombra ambiental.
export function Tarjeta({ className = '', ...resto }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={`rounded-lg border border-tinta/6 bg-surface-container-lowest p-4 shadow-nivel1 ${className}`}
      {...resto}
    />
  )
}
