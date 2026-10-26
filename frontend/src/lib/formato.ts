// CCI peruano de 20 dígitos: banco (3) - agencia (3) - cuenta (12) - control (2).
export function formatearCci(cci: string): string {
  const partes = /^(\d{3})(\d{3})(\d{12})(\d{2})$/.exec(cci)
  return partes ? partes.slice(1).join('-') : cci
}

// "Ana María" → "Ana"
export const primerNombre = (nombres: string) => nombres.trim().split(/\s+/)[0] ?? ''

// Ícono de Material Symbols según el canal del movimiento (semilla y transferencias).
const ICONOS_CANAL: Record<string, string> = {
  tarjeta: 'shopping_cart',
  cajero: 'local_atm',
  app: 'smartphone',
  transferencia: 'swap_horiz',
  agencia: 'store',
}

export function iconoMovimiento(tipo: 'cargo' | 'abono', canal: string): string {
  if (tipo === 'abono') return 'south_west'
  return ICONOS_CANAL[canal] ?? 'receipt_long'
}

export const ETIQUETA_CANAL: Record<string, string> = {
  tarjeta: 'Débito tarjeta',
  cajero: 'Cajero',
  app: 'Banca móvil',
  transferencia: 'Transferencia',
  agencia: 'Agencia',
}
