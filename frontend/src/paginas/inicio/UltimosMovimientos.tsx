import { useQueries } from '@tanstack/react-query'
import { Link } from 'react-router'
import { claves, obtenerMovimientos } from '../../api/banco'
import type { Cuenta, Moneda, Movimiento } from '../../api/tipos'
import { ErrorCarga, Esqueleto } from '../../componentes/EstadoCarga'
import { FilaMovimiento } from '../../componentes/FilaMovimiento'
import { Tarjeta } from '../../componentes/ui/Tarjeta'

const CANTIDAD = 5

// Los últimos movimientos de todas las cuentas, del más reciente al más antiguo.
export function UltimosMovimientos({ cuentas, oculto }: { cuentas: Cuenta[]; oculto: boolean }) {
  const consultas = useQueries({
    queries: cuentas.map((c) => ({
      queryKey: claves.movimientos(c.id_cuenta, CANTIDAD),
      queryFn: () => obtenerMovimientos(c.id_cuenta, CANTIDAD),
    })),
  })
  const fallida = consultas.find((c) => c.isError)
  const cargando = consultas.some((c) => c.isPending)

  const movimientos: { m: Movimiento; moneda: Moneda }[] = consultas
    .flatMap((c, i) => (c.data ?? []).map((m) => ({ m, moneda: cuentas[i]!.moneda })))
    .sort((a, b) => b.m.fecha.localeCompare(a.m.fecha))
    .slice(0, CANTIDAD)

  return (
    <section aria-labelledby="titulo-movimientos" className="flex flex-col gap-2">
      <div className="flex items-center justify-between px-1">
        <h2 id="titulo-movimientos" className="font-titulo text-headline-sm text-primary">
          Últimos movimientos
        </h2>
        {cuentas[0] && (
          <Link to={`/cuentas/${cuentas[0].id_cuenta}`} className="text-label-md text-secondary">
            Ver todos
          </Link>
        )}
      </div>
      {fallida ? (
        <ErrorCarga
          error={fallida.error}
          reintentar={() => consultas.forEach((c) => c.isError && c.refetch())}
        />
      ) : cargando ? (
        <Esqueleto alto="h-16" cantidad={3} />
      ) : movimientos.length === 0 ? (
        <Tarjeta>
          <p className="text-center text-body-md text-on-surface-variant">
            Aún no tienes movimientos.
          </p>
        </Tarjeta>
      ) : (
        <Tarjeta className="py-1">
          <ul className="divide-y divide-divisor">
            {movimientos.map(({ m, moneda }) => (
              <FilaMovimiento
                key={m.id_movimiento}
                movimiento={m}
                moneda={moneda}
                oculto={oculto}
              />
            ))}
          </ul>
        </Tarjeta>
      )}
    </section>
  )
}
