import { QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { sesion } from '../api/sesion'
import { crearClienteConsultas } from '../consultas'
import { rutas } from '../rutas'
import { TOKEN } from './mocks/manejadores'

// Renderiza la app completa en una ruta, con un TanStack Query limpio y sin reintentos.
export function renderizarRuta(ruta: string, estado?: unknown) {
  const consultas = crearClienteConsultas()
  consultas.setDefaultOptions({ queries: { retry: false }, mutations: { retry: false } })
  const { pathname, search } = new URL(ruta, 'http://app')
  const router = createMemoryRouter(rutas, {
    initialEntries: [{ pathname, search, state: estado }],
  })
  const resultado = render(
    <QueryClientProvider client={consultas}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return { ...resultado, router }
}

export function iniciarSesionDePrueba(ref: string | null = 'ref-cliente') {
  sesion.iniciar(TOKEN, ref)
}
