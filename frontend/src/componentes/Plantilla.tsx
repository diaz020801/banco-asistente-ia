import type { ReactNode } from 'react'
import { ChipSesion } from '../sesion/ChipSesion'
import { Icono } from './ui/Icono'

// Cabecera de las pantallas con sesión. La barra de navegación inferior llega en la fase 3.
export function Plantilla({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <div className="mx-auto flex min-h-dvh max-w-md flex-col">
      <header className="sticky top-0 z-40 bg-lienzo/90 pt-segura backdrop-blur-xl">
        <div className="flex h-16 items-center justify-between gap-2 px-margen">
          <div className="flex items-center gap-2">
            <span className="flex size-8 items-center justify-center rounded bg-primary-container text-white">
              <Icono nombre="account_balance" className="text-[20px]" />
            </span>
            <div className="flex flex-col leading-none">
              <span className="font-titulo text-headline-sm text-primary">Amazónico</span>
              <span className="text-label-sm text-on-surface-variant">{titulo}</span>
            </div>
          </div>
          <ChipSesion />
        </div>
      </header>
      <main className="flex flex-1 flex-col gap-4 px-margen pb-8">{children}</main>
    </div>
  )
}
