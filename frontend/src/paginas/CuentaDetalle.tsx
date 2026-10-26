import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router'
import { claves, obtenerMovimientos, obtenerPosicion } from '../api/banco'
import { ErrorCarga, Esqueleto } from '../componentes/EstadoCarga'
import { FilaMovimiento } from '../componentes/FilaMovimiento'
import { Plantilla } from '../componentes/Plantilla'
import { Tarjeta } from '../componentes/ui/Tarjeta'
import { useSaldosOcultos } from '../lib/preferencias'
import { TarjetaCuentaPrincipal } from './inicio/TarjetaCuenta'

const LIMITE = 50

// Detalle de una cuenta con sus movimientos y el saldo después de cada uno (F-03).
export function CuentaDetalle() {
  const { idCuenta = '' } = useParams()
  const posicion = useQuery({ queryKey: claves.posicion, queryFn: obtenerPosicion })
  const movimientos = useQuery({
    queryKey: claves.movimientos(idCuenta, LIMITE),
    queryFn: () => obtenerMovimientos(idCuenta, LIMITE),
  })
  const [ocultos] = useSaldosOcultos()
  const cuenta = posicion.data?.cuentas.find((c) => c.id_cuenta === idCuenta)

  return (
    <Plantilla titulo="Movimientos" volverA="/inicio">
      {posicion.isPending ? (
        <Esqueleto alto="h-48" />
      ) : posicion.isError ? (
        <ErrorCarga error={posicion.error} reintentar={() => posicion.refetch()} />
      ) : cuenta ? (
        <TarjetaCuentaPrincipal cuenta={cuenta} oculto={ocultos} />
      ) : (
        <p role="alert" className="text-body-md text-on-surface-variant">
          No encontramos esta cuenta.
        </p>
      )}

      {cuenta && (
        <section aria-labelledby="titulo-historial" className="flex flex-col gap-2">
          <h2 id="titulo-historial" className="px-1 font-titulo text-headline-sm text-primary">
            Historial
          </h2>
          {movimientos.isPending ? (
            <Esqueleto alto="h-16" cantidad={4} />
          ) : movimientos.isError ? (
            <ErrorCarga error={movimientos.error} reintentar={() => movimientos.refetch()} />
          ) : movimientos.data.length === 0 ? (
            <Tarjeta>
              <p className="text-center text-body-md text-on-surface-variant">
                Esta cuenta aún no tiene movimientos.
              </p>
            </Tarjeta>
          ) : (
            <Tarjeta className="py-1">
              <ul className="divide-y divide-divisor">
                {movimientos.data.map((m) => (
                  <FilaMovimiento
                    key={m.id_movimiento}
                    movimiento={m}
                    moneda={cuenta.moneda}
                    oculto={ocultos}
                    conSaldo
                  />
                ))}
              </ul>
            </Tarjeta>
          )}
        </section>
      )}
    </Plantilla>
  )
}
