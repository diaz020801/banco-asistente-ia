import { mensajeParaCliente } from '../api/errores'
import { Boton } from './ui/Boton'

// Estados comunes de una consulta: cargando (esqueleto) y error con reintento.

export function Esqueleto({ alto = 'h-24', cantidad = 1 }: { alto?: string; cantidad?: number }) {
  return (
    <output className="flex flex-col gap-3" aria-busy="true" aria-label="Cargando">
      {Array.from({ length: cantidad }, (_, i) => (
        <div key={i} className={`${alto} animate-pulse rounded-lg bg-surface-container`} />
      ))}
    </output>
  )
}

export function ErrorCarga({ error, reintentar }: { error: unknown; reintentar: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center gap-3 rounded-lg bg-error-container p-4"
    >
      <p className="text-center text-body-md text-on-error-container">
        {mensajeParaCliente(error)}
      </p>
      <Boton variante="secundario" icono="refresh" onClick={reintentar}>
        Reintentar
      </Boton>
    </div>
  )
}
