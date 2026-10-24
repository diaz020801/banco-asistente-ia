import { Plantilla } from '../componentes/Plantilla'
import { Icono } from '../componentes/ui/Icono'
import { Tarjeta } from '../componentes/ui/Tarjeta'

// Provisional: el chat con SSE llega en la fase 6 (F-04).
export function Asistente() {
  return (
    <Plantilla titulo="Asistente IA">
      <Tarjeta className="flex flex-col items-center gap-3 py-8 text-center">
        <Icono nombre="smart_toy" className="text-[40px] text-naranja" />
        <h1 className="font-titulo text-headline-md text-primary">Asistente IA</h1>
        <p className="text-body-md text-on-surface-variant">En construcción.</p>
      </Tarjeta>
    </Plantilla>
  )
}
