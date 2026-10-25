import { describe, expect, it } from 'vitest'
import { POSICION } from '../../pruebas/mocks/manejadores'
import { datosDe, formatearCuentaDestino, validar, type Formulario } from './validacion'

const base: Formulario = { idOrigen: 'c-pen', tipoDestino: 'cuenta', destino: '', monto: '' }
const cuentas = POSICION.cuentas

describe('validación de la transferencia', () => {
  it.each([
    ['193', '193'],
    ['19311', '193-11'],
    ['1931122334401', '193-11223344-0-1'],
    ['19311223344012999', '193-11223344-0-12'],
  ])('formatea %s como %s', (texto, esperado) => {
    expect(formatearCuentaDestino(texto)).toBe(esperado)
  })

  it('cuenta destino con formato inválido', () => {
    expect(validar({ ...base, destino: '193-1', monto: '1' }, cuentas).destino).toMatch(
      /formato 193-12345678-0-12/,
    )
  })

  it('la misma cuenta por número', () => {
    expect(validar({ ...base, destino: '193-45678912-0-35', monto: '1' }, cuentas).destino).toBe(
      'Es la misma cuenta de origen',
    )
  })

  it('el monto puede ser igual al saldo, no mayor', () => {
    const f = { ...base, destino: '193-11223344-0-12' }
    expect(validar({ ...f, monto: '4850.75' }, cuentas)).toEqual({})
    expect(validar({ ...f, monto: '4850.76' }, cuentas).monto).toBe('No tienes saldo suficiente')
  })

  it('arma los datos con el monto normalizado y la moneda del origen', () => {
    const f = { ...base, idOrigen: 'c-usd', destino: '193-11223344-0-12', monto: '5.5' }
    expect(datosDe(f, cuentas[0]!)).toEqual({
      id_cuenta_origen: 'c-usd',
      cuenta_destino: '193-11223344-0-12',
      monto: '5.50',
      moneda: 'USD',
    })
  })
})
