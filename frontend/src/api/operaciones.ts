// Operaciones que mueven dinero o bloquean: todas piden step-up (huella o TOTP otra vez).
// Sección 4 de docs/guia_frontend.md.

import { pedir } from './cliente'
import type {
  DatosTransferencia,
  EstadoBloqueo,
  PruebaMfa,
  Tarjeta,
  TitularSalida,
  TransferenciaSalida,
  Uuid,
} from './tipos'

export const bloquearTarjeta = (idTarjeta: Uuid, tipo: EstadoBloqueo, stepUp: PruebaMfa) =>
  pedir<Tarjeta>(`/tarjetas/${encodeURIComponent(idTarjeta)}/bloqueo`, {
    metodo: 'POST',
    cuerpo: { tipo, step_up: stepUp },
  })

export const consultarTitular = (cci: string) =>
  pedir<TitularSalida>(`/transferencias/titular?cci=${encodeURIComponent(cci)}`)

// La clave de idempotencia es una por transferencia que el cliente quiere hacer: si se reintenta
// por un corte de red se reenvía la MISMA, y el backend responde 409 si ya la procesó.
export const transferir = (
  datos: DatosTransferencia,
  stepUp: PruebaMfa,
  claveIdempotencia: string,
) =>
  pedir<TransferenciaSalida>('/transferencias', {
    metodo: 'POST',
    cuerpo: { ...datos, step_up: stepUp },
    cabeceras: { 'X-Idempotency-Key': claveIdempotencia },
  })
