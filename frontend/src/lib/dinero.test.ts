import { describe, expect, it } from 'vitest'
import { esMontoValido, formatearMonto, partesDelMonto } from './dinero'

describe('formatearMonto', () => {
  it.each([
    ['4850.75', 'PEN', 'S/ 4,850.75'],
    ['1240', 'USD', 'US$ 1,240.00'],
    ['0.5', 'PEN', 'S/ 0.50'],
    ['1234567.89', 'PEN', 'S/ 1,234,567.89'],
    ['-184.50', 'PEN', '-S/ 184.50'],
    ['007.10', 'USD', 'US$ 7.10'],
    ['999', 'PEN', 'S/ 999.00'],
  ] as const)('%s %s → %s', (monto, moneda, esperado) => {
    expect(formatearMonto(monto, moneda)).toBe(esperado)
  })

  it('no pierde precisión con montos que un float redondearía', () => {
    expect(formatearMonto('99999999999999.99', 'PEN')).toBe('S/ 99,999,999,999,999.99')
  })

  it('rechaza textos que no son montos', () => {
    expect(() => partesDelMonto('12,50')).toThrow('Monto inválido')
    expect(() => partesDelMonto('1.234')).toThrow('Monto inválido')
  })
})

describe('esMontoValido', () => {
  it.each([
    ['10', true],
    ['10.5', true],
    [' 10.50 ', true],
    ['10.505', false],
    ['abc', false],
    ['', false],
  ])('%j → %s', (texto, esperado) => {
    expect(esMontoValido(texto)).toBe(esperado)
  })
})
