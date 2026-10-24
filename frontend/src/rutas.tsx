import { Navigate, type RouteObject } from 'react-router'
import { Catalogo } from './paginas/Catalogo'
import { Inicio } from './paginas/Inicio'
import { PaginaIngreso } from './paginas/ingreso/PaginaIngreso'
import { Seguridad } from './paginas/Seguridad'
import { RutaProtegida } from './sesion/RutaProtegida'

export const rutas: RouteObject[] = [
  { path: '/login', element: <PaginaIngreso /> },
  {
    element: <RutaProtegida />,
    children: [
      { path: '/inicio', element: <Inicio /> },
      { path: '/seguridad', element: <Seguridad /> },
    ],
  },
  // Catálogo de componentes: solo en desarrollo.
  ...(import.meta.env.DEV ? [{ path: '/diseno', element: <Catalogo /> }] : []),
  { path: '*', element: <Navigate to="/inicio" replace /> },
]
