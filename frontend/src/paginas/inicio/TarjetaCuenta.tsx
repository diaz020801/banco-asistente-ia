import { Link } from 'react-router'
import type { Cuenta } from '../../api/tipos'
import { BotonCopiar } from '../../componentes/BotonCopiar'
import { BotonMiQr } from '../../componentes/BotonMiQr'
import { Chip } from '../../componentes/ui/Chip'
import { Icono } from '../../componentes/ui/Icono'
import { Monto } from '../../componentes/ui/Monto'
import { Tarjeta } from '../../componentes/ui/Tarjeta'
import { formatearCci } from '../../lib/formato'

const ICONO_MONEDA = { PEN: 'account_balance_wallet', USD: 'attach_money' }

// Cuenta principal: número, CCI con copiar y su QR para cobrar, saldo disponible y acciones.
export function TarjetaCuentaPrincipal({ cuenta, oculto }: { cuenta: Cuenta; oculto: boolean }) {
  return (
    <Tarjeta className="flex flex-col gap-3">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span className="flex size-9 items-center justify-center rounded bg-primary-fixed text-primary">
            <Icono nombre={ICONO_MONEDA[cuenta.moneda]} className="text-[20px]" />
          </span>
          <div className="flex flex-col">
            <h3 className="font-titulo text-[16px] font-bold text-primary">{cuenta.nombre}</h3>
            <span className="font-mono text-telemetria text-on-surface-variant">
              N.° {cuenta.numero}
            </span>
          </div>
        </div>
        <Chip>Principal</Chip>
      </div>
      <div className="flex items-center justify-between rounded bg-surface-container-low px-3 py-2">
        <div className="flex flex-col">
          <span className="text-label-sm text-on-surface-variant uppercase">
            Código interbancario (CCI)
          </span>
          <span className="font-mono text-body-sm text-primary">{formatearCci(cuenta.cci)}</span>
        </div>
        <div className="flex items-center">
          <BotonMiQr cuenta={cuenta} />
          <BotonCopiar texto={cuenta.cci} etiqueta="Copiar CCI" />
        </div>
      </div>
      <div className="flex flex-col">
        <span className="text-body-sm text-on-surface-variant">Saldo disponible</span>
        <Monto valor={cuenta.saldo} moneda={cuenta.moneda} tamano="hero" oculto={oculto} />
      </div>
      <div className="grid grid-cols-2 gap-2">
        <Link
          to={`/transferir?origen=${cuenta.id_cuenta}`}
          className="flex h-11 items-center justify-center gap-2 rounded-md bg-primary-container/8 text-label-md text-primary-container"
        >
          <Icono nombre="send" className="text-[18px]" />
          Transferir
        </Link>
        <Link
          to={`/cuentas/${cuenta.id_cuenta}`}
          className="flex h-11 items-center justify-center gap-2 rounded-md bg-primary-container/8 text-label-md text-primary-container"
        >
          <Icono nombre="receipt_long" className="text-[18px]" />
          Ver movimientos
        </Link>
      </div>
    </Tarjeta>
  )
}

export function FilaCuenta({ cuenta, oculto }: { cuenta: Cuenta; oculto: boolean }) {
  return (
    <Link
      to={`/cuentas/${cuenta.id_cuenta}`}
      className="flex items-center gap-3 rounded-lg border border-tinta/6 bg-surface-container-lowest p-4 shadow-nivel1 transition active:scale-[0.985]"
    >
      <span className="flex size-9 shrink-0 items-center justify-center rounded bg-primary-fixed text-primary">
        <Icono nombre={ICONO_MONEDA[cuenta.moneda]} className="text-[20px]" />
      </span>
      <div className="flex min-w-0 flex-1 flex-col">
        <span className="font-titulo text-[16px] font-bold text-primary">{cuenta.nombre}</span>
        <span className="font-mono text-telemetria text-on-surface-variant">
          N.° {cuenta.numero}
        </span>
      </div>
      <div className="flex flex-col items-end">
        <span className="text-label-sm text-on-surface-variant">Disponible</span>
        <Monto valor={cuenta.saldo} moneda={cuenta.moneda} tamano="tarjeta" oculto={oculto} />
      </div>
    </Link>
  )
}
