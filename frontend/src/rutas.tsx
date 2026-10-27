import { Navigate, type RouteObject } from 'react-router'
import { PanelAsesor } from './paginas/asesor/PanelAsesor'
import { Asistente } from './paginas/asistente/Asistente'
import { Catalogo } from './paginas/Catalogo'
import { CuentaDetalle } from './paginas/CuentaDetalle'
import { Inicio } from './paginas/inicio/Inicio'
import { PaginaIngreso } from './paginas/ingreso/PaginaIngreso'
import { Operaciones } from './paginas/Operaciones'
import { Seguridad } from './paginas/Seguridad'
import { EscanearQr } from './paginas/transferir/EscanearQr'
import { Transferir } from './paginas/transferir/Transferir'
import { RutaProtegida } from './sesion/RutaProtegida'

export const rutas: RouteObject[] = [
  { path: '/login', element: <PaginaIngreso /> },
  {
    element: <RutaProtegida />,
    children: [
      { path: '/inicio', element: <Inicio /> },
      { path: '/cuentas/:idCuenta', element: <CuentaDetalle /> },
      { path: '/operaciones', element: <Operaciones /> },
      { path: '/transferir', element: <Transferir /> },
      { path: '/escanear', element: <EscanearQr /> },
      { path: '/asistente', element: <Asistente /> },
      { path: '/seguridad', element: <Seguridad /> },
      { path: '/asesor', element: <PanelAsesor /> },
    ],
  },
  // Catálogo de componentes: solo en desarrollo.
  ...(import.meta.env.DEV ? [{ path: '/diseno', element: <Catalogo /> }] : []),
  { path: '*', element: <Navigate to="/inicio" replace /> },
]
