import { NavLink } from 'react-router'
import { Icono } from './ui/Icono'

const DESTINOS = [
  { a: '/inicio', etiqueta: 'Inicio', icono: 'account_balance' },
  { a: '/operaciones', etiqueta: 'Operaciones', icono: 'sync_alt' },
  { a: '/asistente', etiqueta: 'Asistente IA', icono: 'smart_toy', ia: true },
  { a: '/seguridad', etiqueta: 'Seguridad', icono: 'shield' },
]

export function NavegacionInferior() {
  return (
    <nav
      aria-label="Navegación principal"
      className="fixed inset-x-0 bottom-0 z-40 bg-surface/95 pb-segura shadow-[0_-2px_12px_rgba(0,0,0,0.05)] backdrop-blur-xl"
    >
      <ul className="mx-auto flex h-18 max-w-md items-center justify-around">
        {DESTINOS.map((d) => (
          <li key={d.a}>
            <NavLink
              to={d.a}
              className={({ isActive }) =>
                `flex min-h-11 min-w-16 flex-col items-center justify-center gap-0.5 text-label-sm ${isActive ? 'text-secondary' : 'text-on-surface-variant'}`
              }
            >
              {({ isActive }) => (
                <>
                  <span className="relative">
                    <Icono nombre={d.icono} relleno={isActive} className="text-[24px]" />
                    {d.ia && (
                      <span className="absolute -top-1 -right-3 rounded-full bg-accion px-1 font-mono text-[9px] leading-tight font-bold text-white">
                        IA
                      </span>
                    )}
                  </span>
                  {d.etiqueta}
                </>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}
