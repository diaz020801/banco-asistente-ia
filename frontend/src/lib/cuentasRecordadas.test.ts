import { beforeEach, describe, expect, it, vi } from 'vitest'

const plugin = vi.hoisted(() => ({ getData: vi.fn(), setData: vi.fn() }))
vi.mock('@capgo/capacitor-native-biometric', () => ({
  NativeBiometric: plugin,
  AccessControl: { BIOMETRY_CURRENT_SET: 1 },
}))

import {
  almacenDesarrollo,
  almacenNativo,
  crearCuentas,
  obtenerAlmacen,
  type AlmacenCuentas,
  type CuentaRecordada,
} from './cuentasRecordadas'

function enMemoria(inicial: string | null = null): AlmacenCuentas & { valor: string | null } {
  const almacen = {
    valor: inicial,
    leer: async () => almacen.valor,
    escribir: async (v: string) => {
      almacen.valor = v
    },
  }
  return almacen
}

const LUIS: CuentaRecordada = {
  id: 'ref-luis',
  tipo_documento: 'CE',
  documento: '001234567',
  numero_tarjeta: '4557897777987650',
  nombre: 'Luis',
}
const ANA: CuentaRecordada = {
  id: 'ref-ana',
  tipo_documento: 'DNI',
  documento: '70123456',
  numero_tarjeta: '4557895555123456',
  nombre: 'Ana',
}

describe('cuentas recordadas', () => {
  it('recordar agrega y deja elegida la última; recordar otra vez no duplica', async () => {
    const cuentas = crearCuentas(enMemoria())
    await cuentas.recordar(LUIS)
    await cuentas.recordar(ANA)
    await cuentas.recordar({ ...LUIS, nombre: 'Luis A.' })
    const g = await cuentas.leer()
    expect(g.cuentas.map((c) => c.nombre)).toEqual(['Ana', 'Luis A.'])
    expect(g.seleccionada).toBe('ref-luis')
  })

  it('elegir cambia la seleccionada solo si existe', async () => {
    const cuentas = crearCuentas(enMemoria())
    await cuentas.recordar(LUIS)
    await cuentas.recordar(ANA)
    await cuentas.elegir('ref-luis')
    expect((await cuentas.leer()).seleccionada).toBe('ref-luis')
    await cuentas.elegir('no-existe')
    expect((await cuentas.leer()).seleccionada).toBe('ref-luis')
  })

  it('olvidar la elegida pasa a la siguiente; olvidar la última deja la lista vacía', async () => {
    const cuentas = crearCuentas(enMemoria())
    await cuentas.recordar(LUIS)
    await cuentas.recordar(ANA)
    await cuentas.olvidar('ref-ana')
    expect(await cuentas.leer()).toEqual({ cuentas: [LUIS], seleccionada: 'ref-luis' })
    await cuentas.olvidar('ref-luis')
    expect(await cuentas.leer()).toEqual({ cuentas: [], seleccionada: null })
  })

  it('olvidar otra cuenta mantiene la elegida', async () => {
    const cuentas = crearCuentas(enMemoria())
    await cuentas.recordar(LUIS)
    await cuentas.recordar(ANA)
    await cuentas.olvidar('ref-luis')
    expect((await cuentas.leer()).seleccionada).toBe('ref-ana')
  })

  it('un valor dañado o incompleto se trata como vacío', async () => {
    expect(await crearCuentas(enMemoria('{no es json')).leer()).toEqual({
      cuentas: [],
      seleccionada: null,
    })
    expect(await crearCuentas(enMemoria('{}')).leer()).toEqual({
      cuentas: [],
      seleccionada: null,
    })
  })
})

describe('dónde se guardan', () => {
  beforeEach(() => Object.values(plugin).forEach((f) => f.mockReset()))

  it('APK: Keystore (cifrado, sin pedir la huella para leer); dev: localStorage; web: nada', () => {
    expect(obtenerAlmacen(true, false)).toBe(almacenNativo)
    expect(obtenerAlmacen(false, true)).toBe(almacenDesarrollo)
    expect(obtenerAlmacen(false, false)).toBeNull()
  })

  it('el almacén nativo usa setData/getData SIN control biométrico', async () => {
    plugin.setData.mockResolvedValue(undefined)
    plugin.getData.mockResolvedValue({ value: '{"cuentas":[]}' })
    await almacenNativo.escribir('x')
    expect(plugin.setData).toHaveBeenCalledWith({ key: 'cuentas-recordadas', value: 'x' })
    await expect(almacenNativo.leer()).resolves.toBe('{"cuentas":[]}')
  })

  it('sin datos guardados ("No data found") devuelve null', async () => {
    plugin.getData.mockRejectedValue(new Error('No data found'))
    await expect(almacenNativo.leer()).resolves.toBeNull()
  })

  it('el de desarrollo tolera un localStorage bloqueado', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('bloqueado')
    })
    await expect(almacenDesarrollo.leer()).resolves.toBeNull()
  })
})
