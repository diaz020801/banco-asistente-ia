import { QueryClient } from '@tanstack/react-query'
import { ErrorApi } from './api/errores'

// Un 4xx no se arregla reintentando (401 ya cerró la sesión, 409 es idempotencia).
function reintentar(fallos: number, error: unknown): boolean {
  if (error instanceof ErrorApi && error.status >= 400 && error.status < 500) return false
  return fallos < 2
}

export function crearClienteConsultas(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: reintentar, refetchOnWindowFocus: false, staleTime: 15_000 },
      mutations: { retry: false },
    },
  })
}
