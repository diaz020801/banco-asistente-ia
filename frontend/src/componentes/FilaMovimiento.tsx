import type { Moneda, Movimiento } from '../api/tipos'
import { formatearFechaMovimiento } from '../lib/fechas'
import { ETIQUETA_CANAL, iconoMovimiento } from '../lib/formato'
import { Icono } from './ui/Icono'
import { Monto } from './ui/Monto'

interface Props {
  movimiento: Movimiento
  moneda: Moneda
  oculto?: boolean
  // En el detalle de la cuenta se muestra el saldo que quedó después del movimiento.
  conSaldo?: boolean
}

export function FilaMovimiento({ movimiento: m, moneda, oculto = false, conSaldo = false }: Props) {
  const abono = m.tipo === 'abono'
  return (
    <li className="flex items-center gap-3 py-3">
      <span
        className={`flex size-10 shrink-0 items-center justify-center rounded-full ${abono ? 'bg-exito/10 text-exito' : 'bg-critico/8 text-critico'}`}
      >
        <Icono nombre={iconoMovimiento(m.tipo, m.canal)} className="text-[20px]" />
      </span>
      <div className="flex min-w-0 flex-1 flex-col">
        <span className="truncate text-body-lg font-medium text-tinta">{m.descripcion}</span>
        <span className="text-body-sm text-on-surface-variant">
          {formatearFechaMovimiento(m.fecha)} · {ETIQUETA_CANAL[m.canal] ?? m.canal}
        </span>
      </div>
      <div className="flex flex-col items-end">
        <Monto valor={m.monto} moneda={moneda} tipo={m.tipo} oculto={oculto} />
        {conSaldo && !oculto && (
          <span className="font-mono text-telemetria text-on-surface-variant">
            Saldo <Monto valor={m.saldo_resultante} moneda={moneda} className="text-telemetria" />
          </span>
        )}
      </div>
    </li>
  )
}
