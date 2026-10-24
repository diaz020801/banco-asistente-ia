import { describe, expect, it } from 'vitest'
import { formatearFechaMovimiento } from './fechas'
import { formatearCci, iconoMovimiento, primerNombre } from './formato'

describe('formatearFechaMovimiento (hora de Lima, UTC-5)', () => {
  const ahora = new Date('2026-10-24T20:00:00Z') // 15:00 en Lima

  it('hoy', () => {
    expect(formatearFechaMovimiento('2026-10-24T19:20:00Z', ahora)).toBe('Hoy 14:20')
  })

  it('ayer', () => {
    expect(formatearFechaMovimiento('2026-10-24T00:40:00Z', ahora)).toBe('Ayer 19:40')
  })

  it('antes de ayer: día y mes', () => {
    expect(formatearFechaMovimiento('2026-10-16T15:05:00Z', ahora)).toMatch(/^16 oct\.? 10:05$/)
  })

  it('usa el día de Lima, no el de UTC', () => {
    // 03:00 UTC del 25 son las 22:00 del 24 en Lima.
    const noche = new Date('2026-10-25T03:00:00Z')
    expect(formatearFechaMovimiento('2026-10-25T02:30:00Z', noche)).toBe('Hoy 21:30')
  })
})

describe('formato', () => {
  it('CCI en grupos 3-3-12-2', () => {
    expect(formatearCci('00219345678912000035')).toBe('002-193-456789120000-35')
    expect(formatearCci('123')).toBe('123')
  })

  it('primer nombre', () => {
    expect(primerNombre('  Ana María ')).toBe('Ana')
    expect(primerNombre('')).toBe('')
  })

  it('ícono por tipo y canal', () => {
    expect(iconoMovimiento('abono', 'tarjeta')).toBe('south_west')
    expect(iconoMovimiento('cargo', 'cajero')).toBe('local_atm')
    expect(iconoMovimiento('cargo', 'desconocido')).toBe('receipt_long')
  })
})
