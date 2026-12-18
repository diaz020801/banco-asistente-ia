import { useState } from 'react'
import { Boton } from '../componentes/ui/Boton'
import { HojaInferior } from '../componentes/ui/HojaInferior'
import { renovarSesion, salir, useInactividad } from './ganchos'

// F-07 (RNF-03): avisa antes de cerrar la sesión por inactividad.
export function AvisoInactividad() {
  const { restanteS, aviso, renovable } = useInactividad()
  const [renovando, setRenovando] = useState(false)

  const seguir = async () => {
    setRenovando(true)
    try {
      await renovarSesion()
    } catch {
      // Si ya venció, el 401 cerró la sesión y la ruta protegida lleva al login.
    } finally {
      setRenovando(false)
    }
  }

  return (
    <HojaInferior abierta={aviso && restanteS > 0} titulo="¿Sigues ahí?">
      <p className="mb-5 text-body-lg text-on-surface" aria-live="polite">
        Por seguridad cerraremos tu sesión en{' '}
        <strong className="font-mono tabular text-critico">{restanteS} s</strong>
        {renovable ? ' si no hay actividad.' : ': la sesión llegó a su tiempo máximo.'}
      </p>
      <div className="flex flex-col gap-3">
        {renovable && (
          <Boton ancho icono="lock_clock" cargando={renovando} onClick={seguir}>
            Seguir conectado
          </Boton>
        )}
        <Boton variante="secundario" ancho icono="logout" onClick={() => salir('salida')}>
          Cerrar sesión
        </Boton>
      </div>
    </HojaInferior>
  )
}
