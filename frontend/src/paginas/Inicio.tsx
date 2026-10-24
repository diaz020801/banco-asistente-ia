import { Link } from 'react-router'
import { Plantilla } from '../componentes/Plantilla'
import { Boton } from '../componentes/ui/Boton'
import { Icono } from '../componentes/ui/Icono'
import { Tarjeta } from '../componentes/ui/Tarjeta'
import { salir } from '../sesion/ganchos'

// Provisional (fase 2): en la fase 3 pasa a ser la posición consolidada.
export function Inicio() {
  return (
    <Plantilla titulo="Inicio">
      <h1 className="pt-2 font-titulo text-headline-lg text-primary">Bienvenido</h1>
      <Tarjeta className="flex flex-col gap-3">
        <p className="text-body-md text-on-surface-variant">
          Sesión verificada con segundo factor. La posición consolidada llega en la fase 3.
        </p>
        <Link
          to="/seguridad"
          className="flex items-center gap-2 text-label-md text-primary-container underline"
        >
          <Icono nombre="fingerprint" />
          Seguridad y huella
        </Link>
        <Boton variante="secundario" icono="logout" onClick={() => salir('salida')}>
          Cerrar sesión
        </Boton>
      </Tarjeta>
    </Plantilla>
  )
}
