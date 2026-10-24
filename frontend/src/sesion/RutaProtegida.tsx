import { Navigate, Outlet } from 'react-router'
import { sesion } from '../api/sesion'
import { AvisoInactividad } from './AvisoInactividad'
import { useSesionActiva } from './ganchos'

// RNF-03: sin sesión verificada no se ve ninguna pantalla del banco.
export function RutaProtegida() {
  const activa = useSesionActiva()
  if (!activa) {
    return <Navigate to="/login" replace state={{ motivo: sesion.motivoCierre() }} />
  }
  return (
    <>
      <Outlet />
      <AvisoInactividad />
    </>
  )
}
