import { Chip } from '../componentes/ui/Chip'
import { useInactividad } from './ganchos'

// Tiempo real que le queda a la sesión (no un contador decorativo como el de Stitch).
export function ChipSesion() {
  const { restanteS, aviso } = useInactividad()
  const minutos = Math.floor(restanteS / 60)
  const segundos = String(restanteS % 60).padStart(2, '0')
  return (
    <Chip tono={aviso ? 'critico' : 'exito'} icono="lock">
      <span className="tabular" aria-hidden>
        Sesión {minutos}:{segundos}
      </span>
      <span className="sr-only">{`La sesión vence en ${minutos} min ${segundos} s`}</span>
    </Chip>
  )
}
