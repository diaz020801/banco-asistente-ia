import { QueryClientProvider } from '@tanstack/react-query'
import { createBrowserRouter, RouterProvider } from 'react-router'
import { sesion } from './api/sesion'
import { AvisoActualizacion } from './componentes/AvisoActualizacion'
import { crearClienteConsultas } from './consultas'
import { rutas } from './rutas'

const router = createBrowserRouter(rutas)
const consultas = crearClienteConsultas()
// Al salir no debe quedar en memoria nada del cliente anterior (saldos, movimientos).
sesion.alCerrar(() => consultas.clear())

export function App() {
  return (
    <QueryClientProvider client={consultas}>
      <AvisoActualizacion />
      <RouterProvider router={router} />
    </QueryClientProvider>
  )
}
