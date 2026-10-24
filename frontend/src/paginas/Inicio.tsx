import { Link } from 'react-router'
import { Icono } from '../componentes/ui/Icono'

// Provisional (fase 1): en la fase 2 esta ruta pasa a ser el login.
export function Inicio() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col items-center justify-center gap-4 px-margen text-center">
      <span className="flex size-14 items-center justify-center rounded-lg bg-primary-container text-white shadow-nivel2">
        <Icono nombre="account_balance" className="text-[32px]" />
      </span>
      <h1 className="font-titulo text-headline-lg text-primary">Banco Amazónico</h1>
      <p className="text-body-md text-on-surface-variant">Banca Móvil & Asistente IA</p>
      {import.meta.env.DEV && (
        <Link to="/diseno" className="text-label-md text-secondary underline">
          Ver catálogo de componentes
        </Link>
      )}
    </main>
  )
}
