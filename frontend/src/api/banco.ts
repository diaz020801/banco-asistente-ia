// Cuentas, movimientos y tarjetas (sección 4 de docs/guia_frontend.md). Todas con la sesión.

import { pedir } from './cliente'
import type { Movimiento, PosicionSalida, Tarjeta, Uuid } from './tipos'

export const claves = {
  posicion: ['posicion'] as const,
  movimientos: (idCuenta: Uuid, limite: number) => ['movimientos', idCuenta, limite] as const,
  tarjetas: ['tarjetas'] as const,
}

export const obtenerPosicion = () => pedir<PosicionSalida>('/cuentas')

export const obtenerMovimientos = (idCuenta: Uuid, limite: number) =>
  pedir<Movimiento[]>(`/cuentas/${encodeURIComponent(idCuenta)}/movimientos?limite=${limite}`)

export const obtenerTarjetas = () => pedir<Tarjeta[]>('/tarjetas')
