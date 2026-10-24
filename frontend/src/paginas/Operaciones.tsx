import { useQuery } from '@tanstack/react-query'
import { claves, obtenerPosicion, obtenerTarjetas } from '../api/banco'
import type { EstadoTarjeta, Tarjeta as TarjetaBanco } from '../api/tipos'
import { ErrorCarga, Esqueleto } from '../componentes/EstadoCarga'
import { Plantilla } from '../componentes/Plantilla'
import { Chip } from '../componentes/ui/Chip'
import { Icono } from '../componentes/ui/Icono'

const ESTADOS: Record<EstadoTarjeta, { texto: string; tono: 'exito' | 'naranja' | 'critico' }> = {
  activa: { texto: 'Activa', tono: 'exito' },
  bloqueo_temporal: { texto: 'Bloqueo temporal', tono: 'naranja' },
  bloqueada: { texto: 'Bloqueada', tono: 'critico' },
}

// Tarjetas del cliente (F-03). Transferir y bloquear se agregan en la fase 4.
export function Operaciones() {
  const tarjetas = useQuery({ queryKey: claves.tarjetas, queryFn: obtenerTarjetas })
  const posicion = useQuery({ queryKey: claves.posicion, queryFn: obtenerPosicion })
  const nombreCuenta = (id: string) =>
    posicion.data?.cuentas.find((c) => c.id_cuenta === id)?.nombre

  return (
    <Plantilla titulo="Operaciones">
      <h1 className="font-titulo text-headline-lg text-primary">Operaciones</h1>
      <section aria-labelledby="titulo-tarjetas" className="flex flex-col gap-2">
        <h2 id="titulo-tarjetas" className="px-1 font-titulo text-headline-sm text-primary">
          Mis tarjetas
        </h2>
        {tarjetas.isPending ? (
          <Esqueleto alto="h-28" />
        ) : tarjetas.isError ? (
          <ErrorCarga error={tarjetas.error} reintentar={() => tarjetas.refetch()} />
        ) : tarjetas.data.length === 0 ? (
          <p className="text-body-md text-on-surface-variant">No tienes tarjetas.</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {tarjetas.data.map((t) => (
              <TarjetaDebito key={t.id_tarjeta} tarjeta={t} cuenta={nombreCuenta(t.id_cuenta)} />
            ))}
          </ul>
        )}
      </section>
    </Plantilla>
  )
}

// Tarjeta física en azul (DESIGN.md: degradado navy). Solo últimos 4 dígitos: el backend no
// guarda el número completo.
function TarjetaDebito({ tarjeta, cuenta }: { tarjeta: TarjetaBanco; cuenta?: string }) {
  const estado = ESTADOS[tarjeta.estado]
  return (
    <li className="flex flex-col gap-6 rounded-lg bg-linear-135 from-primary-container to-[#001b5e] p-5 text-white shadow-nivel2">
      <div className="flex items-start justify-between">
        <div className="flex flex-col">
          <span className="text-label-sm text-primary-fixed-dim uppercase">Tarjeta de débito</span>
          {cuenta && <span className="text-body-sm text-surface-container-highest">{cuenta}</span>}
        </div>
        <Chip tono={estado.tono} className="bg-white/90">
          {estado.texto}
        </Chip>
      </div>
      <div className="flex items-center justify-between">
        <span
          className="font-mono text-headline-sm tracking-widest"
          aria-label={`Tarjeta terminada en ${tarjeta.ultimos4}`}
        >
          •••• •••• •••• {tarjeta.ultimos4}
        </span>
        <Icono nombre="contactless" className="text-[28px] text-primary-fixed-dim" />
      </div>
    </li>
  )
}
