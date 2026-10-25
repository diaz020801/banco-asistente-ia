import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { ChipSesion } from '../sesion/ChipSesion'
import { NavegacionInferior } from './NavegacionInferior'
import { Icono } from './ui/Icono'

interface Props {
  titulo: string
  children: ReactNode
  // Pantallas de segundo nivel (detalle de cuenta): flecha para volver.
  volverA?: string
  // El panel del asesor no usa la barra del cliente.
  sinNavegacion?: boolean
}

// Cabecera y navegación de las pantallas con sesión.
export function Plantilla({ titulo, children, volverA, sinNavegacion = false }: Props) {
  return (
    <div className="mx-auto flex min-h-dvh max-w-md flex-col">
      <header className="sticky top-0 z-30 bg-lienzo/90 pt-segura backdrop-blur-xl">
        <div className="flex h-16 items-center justify-between gap-2 px-margen">
          <div className="flex items-center gap-2">
            {volverA ? (
              <Link
                to={volverA}
                aria-label="Volver"
                className="-ml-2 rounded-full p-2 text-primary"
              >
                <Icono nombre="arrow_back" />
              </Link>
            ) : (
              <span className="flex size-8 items-center justify-center rounded bg-primary-container text-white">
                <Icono nombre="account_balance" className="text-[20px]" />
              </span>
            )}
            <div className="flex flex-col leading-none">
              <span className="font-titulo text-headline-sm text-primary">Amazónico</span>
              <span className="text-label-sm text-on-surface-variant">{titulo}</span>
            </div>
          </div>
          <ChipSesion />
        </div>
      </header>
      <main
        className={`flex flex-1 flex-col gap-5 px-margen pt-2 ${sinNavegacion ? 'pb-8' : 'pb-28'}`}
      >
        {children}
      </main>
      {!sinNavegacion && <NavegacionInferior />}
    </div>
  )
}
