import type { Cuenta, DatosTransferencia } from '../../api/tipos'
import { aCentimos, esMontoValido, normalizarMonto } from '../../lib/dinero'

export type TipoDestino = 'cci' | 'cuenta'

export interface Formulario {
  idOrigen: string
  tipoDestino: TipoDestino
  destino: string
  monto: string
}

export type ErroresTransferencia = Partial<Record<'origen' | 'destino' | 'monto', string>>

export const PATRON_DESTINO: Record<TipoDestino, RegExp> = {
  cci: /^\d{20}$/,
  cuenta: /^\d{3}-\d{8}-\d-\d{2}$/,
}

// Mientras se escribe: "1934567891203" → "193-45678912-0-3" (formato 3-8-1-2).
export function formatearCuentaDestino(texto: string): string {
  const d = texto.replace(/\D/g, '').slice(0, 14)
  const cortes = [3, 11, 12]
  return [...d].map((c, i) => (cortes.includes(i) ? `-${c}` : c)).join('')
}

function errorDeMonto(monto: string, origen: Cuenta | undefined): string | undefined {
  if (!esMontoValido(monto)) return 'Escribe un monto válido, por ejemplo 150.50'
  if (aCentimos(monto) <= 0n) return 'El monto debe ser mayor que cero'
  if (origen && aCentimos(monto) > aCentimos(origen.saldo)) return 'No tienes saldo suficiente'
  return undefined
}

export function validar(f: Formulario, cuentas: Cuenta[]): ErroresTransferencia {
  const origen = cuentas.find((c) => c.id_cuenta === f.idOrigen)
  const errores: ErroresTransferencia = {}
  if (!origen) errores.origen = 'Elige la cuenta de origen'
  if (!PATRON_DESTINO[f.tipoDestino].test(f.destino)) {
    errores.destino =
      f.tipoDestino === 'cci'
        ? 'El CCI tiene 20 dígitos'
        : 'El número de cuenta tiene el formato 193-12345678-0-12'
  }
  if (origen && f.destino === (f.tipoDestino === 'cci' ? origen.cci : origen.numero)) {
    errores.destino = 'Es la misma cuenta de origen'
  }
  const monto = errorDeMonto(f.monto, origen)
  if (monto) errores.monto = monto
  return errores
}

// Exactamente lo que irá en el desafío de la huella y en POST /transferencias.
export function datosDe(f: Formulario, origen: Cuenta): DatosTransferencia {
  const destino =
    f.tipoDestino === 'cci' ? { cci_destino: f.destino } : { cuenta_destino: f.destino }
  return {
    id_cuenta_origen: origen.id_cuenta,
    ...destino,
    monto: normalizarMonto(f.monto),
    moneda: origen.moneda,
  }
}
