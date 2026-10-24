import { QueryClientProvider } from '@tanstack/react-query'
import { createBrowserRouter, RouterProvider } from 'react-router'
import { crearClienteConsultas } from './consultas'
import { rutas } from './rutas'

const router = createBrowserRouter(rutas)
const consultas = crearClienteConsultas()

export function App() {
  return (
    <QueryClientProvider client={consultas}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  )
}
