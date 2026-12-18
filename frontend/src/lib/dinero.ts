// El dinero llega como texto ("4850.75") y se formatea como texto: nunca pasa por un number de JS,
// así no hay errores de coma flotante. Formato peruano: "S/ 4,850.75", "US$ 1,240.00".

import type { Dinero, Moneda } from '../api/tipos'

export const SIMBOLO: Record<Moneda, string> = { PEN: 'S/', USD: 'US$' }

const MONTO = /^(-?)(\d+)(?:\.(\d{1,2}))?$/

export function esMontoValido(texto: string): boolean {
  return MONTO.test(texto.trim())
}

// "4850.7" → { signo: '', entero: '4,850', decimales: '70' }
export function partesDelMonto(monto: Dinero): {
  signo: '' | '-'
  entero: string
  decimales: string
} {
  const partes = MONTO.exec(monto.trim())
  if (!partes) throw new Error(`Monto inválido: ${monto}`)
  const [, signo = '', entero = '0', decimales = ''] = partes
  const sinCeros = entero.replace(/^0+(?=\d)/, '')
  return {
    signo: signo as '' | '-',
    entero: sinCeros.replace(/\B(?=(\d{3})+(?!\d))/g, ','),
    decimales: decimales.padEnd(2, '0'),
  }
}

export function formatearMonto(monto: Dinero, moneda: Moneda): string {
  const { signo, entero, decimales } = partesDelMonto(monto)
  return `${signo}${SIMBOLO[moneda]} ${entero}.${decimales}`
}

// Comparar y restar montos en céntimos con BigInt: exacto, sin coma flotante.
export function aCentimos(monto: Dinero): bigint {
  const partes = MONTO.exec(monto.trim())
  if (!partes) throw new Error(`Monto inválido: ${monto}`)
  const [, signo = '', entero = '0', decimales = ''] = partes
  const valor = BigInt(entero) * 100n + BigInt(decimales.padEnd(2, '0'))
  return signo === '-' ? -valor : valor
}

export function deCentimos(centimos: bigint): Dinero {
  const negativo = centimos < 0n
  const absoluto = negativo ? -centimos : centimos
  const decimales = String(absoluto % 100n).padStart(2, '0')
  return `${negativo ? '-' : ''}${absoluto / 100n}.${decimales}`
}

// "50" → "50.00": el mismo texto va en el desafío de la huella y en la transferencia.
export const normalizarMonto = (monto: Dinero): Dinero => deCentimos(aCentimos(monto))

export const restarMontos = (a: Dinero, b: Dinero): Dinero =>
  deCentimos(aCentimos(a) - aCentimos(b))
