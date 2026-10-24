import { Navigate, type RouteObject } from 'react-router'
import { Catalogo } from './paginas/Catalogo'
import { Inicio } from './paginas/Inicio'

export const rutas: RouteObject[] = [
  { path: '/', element: <Inicio /> },
  // Catálogo de componentes: solo en desarrollo.
  ...(import.meta.env.DEV ? [{ path: '/diseno', element: <Catalogo /> }] : []),
  { path: '*', element: <Navigate to="/" replace /> },
]
