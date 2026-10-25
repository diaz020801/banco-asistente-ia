import { Boton } from '../../componentes/ui/Boton'
import { Chip } from '../../componentes/ui/Chip'
import { Icono } from '../../componentes/ui/Icono'
import { Monto } from '../../componentes/ui/Monto'
import type { Dinero, Moneda } from '../../api/tipos'
import type { AccionChat } from './estadoChat'

// La IA solo prepara la operación; el banco la ejecuta cuando el cliente la autoriza con su
// segundo factor (la regla de diseño más importante del proyecto).

export function ResumenAccion({ accion }: { accion: AccionChat }) {
  const r = accion.resumen
  if (r.tipo === 'bloquear_tarjeta') {
    return (
      <div className="flex flex-col gap-1">
        <span className="font-titulo text-headline-sm text-primary">
          {r.tipo_bloqueo === 'bloqueada' ? 'Bloqueo definitivo' : 'Bloqueo temporal'} · ••••{' '}
          {r.ultimos4}
        </span>
        <span className="text-body-md text-on-surface-variant">
          {r.tipo_bloqueo === 'bloqueada'
            ? 'La tarjeta queda anulada. No se puede revertir.'
            : 'La tarjeta deja de funcionar para compras y retiros.'}
        </span>
      </div>
    )
  }
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-body-md">
      <dt className="text-on-surface-variant">Monto</dt>
      <dd className="text-right">
        <Monto valor={r.monto} moneda={r.moneda} tamano="tarjeta" />
      </dd>
      <dt className="text-on-surface-variant">Para</dt>
      <dd className="text-right font-semibold text-primary">{r.titular_destino}</dd>
      <dt className="text-on-surface-variant">Desde</dt>
      <dd className="text-right text-primary">{r.cuenta_origen}</dd>
      <dt className="text-on-surface-variant">Saldo después</dt>
      <dd className="text-right">
        <Monto valor={r.saldo_despues} moneda={r.moneda} />
      </dd>
    </dl>
  )
}

interface Props {
  accion: AccionChat
  alConfirmar: () => void
}

export function TarjetaAccion({ accion, alConfirmar }: Props) {
  return (
    <div className="flex flex-col gap-3 rounded-lg border border-tinta/6 bg-surface-container-lowest p-4 shadow-nivel1">
      <div className="flex items-center justify-between gap-2">
        <Chip tono="biometria" icono="verified_user">
          Requiere tu autorización
        </Chip>
        <EstadoAccion accion={accion} />
      </div>
      <ResumenAccion accion={accion} />
      <p className="flex gap-1.5 text-body-sm text-on-surface-variant">
        <Icono nombre="info" className="text-[16px]" />
        El asistente solo preparó la operación: la ejecuta el banco cuando la autorizas.
      </p>
      {accion.estado === 'pendiente' && (
        <Boton ancho icono="fingerprint" onClick={alConfirmar}>
          Autorizar con huella o código
        </Boton>
      )}
      {accion.estado === 'confirmada' && <Resultado accion={accion} />}
      {accion.estado === 'no_disponible' && (
        <p role="alert" className="text-body-sm text-critico">
          {accion.aviso ?? 'Esta operación ya no está disponible.'} Pídela de nuevo al asistente.
        </p>
      )}
    </div>
  )
}

function EstadoAccion({ accion }: { accion: AccionChat }) {
  if (accion.estado === 'confirmada') return <Chip tono="exito">Hecho</Chip>
  if (accion.estado === 'no_disponible') return <Chip tono="critico">No disponible</Chip>
  return <Chip tono="naranja">Pendiente</Chip>
}

function Resultado({ accion }: { accion: AccionChat }) {
  const r = accion.resultado ?? {}
  if (accion.datos.tipo === 'bloquear_tarjeta') {
    return (
      <output className="block rounded bg-exito/10 px-3 py-2 text-body-md text-exito">
        Listo: la tarjeta •••• {String(r.ultimos4 ?? '')} quedó{' '}
        {r.estado_tarjeta === 'bloqueada' ? 'bloqueada' : 'en bloqueo temporal'}.
      </output>
    )
  }
  const moneda = (r.moneda === 'USD' ? 'USD' : 'PEN') as Moneda
  return (
    <output className="flex flex-col gap-1 rounded bg-exito/10 px-3 py-2 text-body-md text-exito">
      <span>Transferencia realizada a {String(r.titular_destino ?? '')}.</span>
      {typeof r.saldo_resultante === 'string' && (
        <span>
          Tu saldo: <Monto valor={r.saldo_resultante as Dinero} moneda={moneda} />
        </span>
      )}
    </output>
  )
}
