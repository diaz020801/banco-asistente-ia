import { Link } from 'react-router'
import type { Cuenta, DatosTransferencia } from '../../api/tipos'
import { Icono } from '../../componentes/ui/Icono'
import { Monto } from '../../componentes/ui/Monto'
import { Tarjeta } from '../../componentes/ui/Tarjeta'
import { restarMontos } from '../../lib/dinero'
import { formatearCci } from '../../lib/formato'
import type { Resultado } from './Transferir'

interface PropsResumen {
  datos: DatosTransferencia
  origen: Cuenta
  titular: string | null
  clave: string
}

// Lo que el cliente autoriza: monto, origen con su saldo después del cargo, destino y titular.
export function ResumenTransferencia({ datos, origen, titular, clave }: PropsResumen) {
  const destino = datos.cci_destino ? formatearCci(datos.cci_destino) : datos.cuenta_destino
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col items-center gap-1 rounded-md bg-surface-container-low py-4">
        <span className="text-label-sm text-on-surface-variant uppercase">Monto a enviar</span>
        <Monto valor={datos.monto} moneda={datos.moneda} tamano="hero" />
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-2 text-body-md">
        <dt className="text-on-surface-variant">Desde</dt>
        <dd className="text-right text-primary">{origen.nombre}</dd>
        <dt className="text-on-surface-variant">Saldo después</dt>
        <dd className="text-right">
          <Monto valor={restarMontos(origen.saldo, datos.monto)} moneda={origen.moneda} />
        </dd>
        <dt className="text-on-surface-variant">Hacia</dt>
        <dd className="text-right font-mono text-body-sm break-all text-primary">{destino}</dd>
        {titular && (
          <>
            <dt className="text-on-surface-variant">Titular</dt>
            <dd className="text-right font-semibold text-primary">{titular}</dd>
          </>
        )}
      </dl>
      <p className="font-mono text-telemetria text-on-surface-variant">
        Clave de operación {clave.slice(0, 8)} · si se corta la conexión y reintentas, no se cobra
        dos veces
      </p>
    </div>
  )
}

export function ResultadoTransferencia({
  resultado,
  origen,
}: {
  resultado: Resultado
  origen: Cuenta
}) {
  return (
    <Tarjeta className="flex flex-col items-center gap-4 py-8 text-center">
      <span className="flex size-16 items-center justify-center rounded-full bg-exito/10 text-exito">
        <Icono nombre="check_circle" relleno className="text-[40px]" />
      </span>
      {resultado.tipo === 'hecha' ? (
        <>
          <h2 className="font-titulo text-headline-md text-primary">Transferencia realizada</h2>
          <Monto
            valor={resultado.transferencia.monto}
            moneda={resultado.transferencia.moneda}
            tamano="hero"
          />
          <p className="text-body-md text-on-surface-variant">
            Enviada a <strong>{resultado.transferencia.titular_destino}</strong>
          </p>
          <p className="text-body-md text-on-surface-variant">
            Saldo en {origen.nombre}:{' '}
            <Monto valor={resultado.transferencia.saldo_resultante} moneda={origen.moneda} />
          </p>
          <span className="font-mono text-telemetria text-on-surface-variant">
            Operación {resultado.transferencia.id_transferencia.slice(0, 8)}
          </span>
        </>
      ) : (
        <>
          <h2 className="font-titulo text-headline-md text-primary">
            Esta transferencia ya se había realizado
          </h2>
          <p className="text-body-md text-on-surface-variant">
            El banco ya la procesó antes (por ejemplo, si se cortó la conexión). No se volvió a
            cobrar.
          </p>
          <span className="font-mono text-telemetria text-on-surface-variant">
            Operación {resultado.id_transferencia.slice(0, 8)}
          </span>
        </>
      )}
      <Link to="/inicio" className="text-label-md text-secondary underline">
        Volver al inicio
      </Link>
    </Tarjeta>
  )
}
