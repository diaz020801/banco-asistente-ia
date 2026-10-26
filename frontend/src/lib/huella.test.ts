import { beforeEach, describe, expect, it, vi } from 'vitest'

const plugin = vi.hoisted(() => ({
  isAvailable: vi.fn(),
  setData: vi.fn(),
  getSecureData: vi.fn(),
  deleteData: vi.fn(),
}))
vi.mock('@capgo/capacitor-native-biometric', () => ({
  NativeBiometric: plugin,
  AccessControl: { BIOMETRY_CURRENT_SET: 1 },
}))

import { firmarDesafio, resumenSha256 } from './firma'
import {
  dispositivos,
  ErrorHuella,
  firmarConHuella,
  huellaNativa,
  huellaSimulada,
  obtenerHuella,
  referenciaCliente,
} from './huella'

describe('firmarDesafio', () => {
  it('es HMAC-SHA256 en hex (RFC 4231, caso 2)', async () => {
    const firma = await firmarDesafio(btoa('Jefe'), 'what do ya want for nothing?')
    expect(firma).toBe('5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843')
  })

  it('resumenSha256', async () => {
    expect(await resumenSha256('abc')).toBe(
      'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
    )
  })
})

describe('huellaNativa (@capgo/capacitor-native-biometric)', () => {
  beforeEach(() => Object.values(plugin).forEach((f) => f.mockReset()))

  it('guarda la clave protegida por la huella actual (BIOMETRY_CURRENT_SET)', async () => {
    plugin.setData.mockResolvedValue(undefined)
    await huellaNativa.guardarClave('ref', 'clave')
    expect(plugin.setData).toHaveBeenCalledWith(
      expect.objectContaining({ key: 'clave-dispositivo-ref', value: 'clave', accessControl: 1 }),
    )
  })

  it('lee la clave con el diálogo de huella', async () => {
    plugin.getSecureData.mockResolvedValue({ value: 'clave' })
    await expect(huellaNativa.leerClave('ref', 'Ingresar')).resolves.toBe('clave')
    expect(plugin.getSecureData).toHaveBeenCalledWith(
      expect.objectContaining({ key: 'clave-dispositivo-ref', subtitle: 'Ingresar' }),
    )
  })

  it.each([
    [16, 'cancelada'],
    [11, 'cancelada'],
    [21, 'sin_clave'],
    [10, 'fallo'],
    ['x', 'fallo'],
  ])('el código %s se traduce a %s', async (code, motivo) => {
    plugin.getSecureData.mockRejectedValue({ code: String(code) })
    await expect(huellaNativa.leerClave('ref', 'm')).rejects.toMatchObject({ motivo })
  })

  it('si no se pudo guardar la clave lanza ErrorHuella', async () => {
    plugin.setData.mockRejectedValue({ code: '16' })
    await expect(huellaNativa.guardarClave('ref', 'c')).rejects.toBeInstanceOf(ErrorHuella)
  })

  it('disponible según el plugin, y false si el plugin falla', async () => {
    plugin.isAvailable.mockResolvedValueOnce({ isAvailable: true })
    await expect(huellaNativa.disponible()).resolves.toBe(true)
    plugin.isAvailable.mockRejectedValueOnce(new Error('sin plugin'))
    await expect(huellaNativa.disponible()).resolves.toBe(false)
  })

  it('borrar la clave no falla aunque no exista', async () => {
    plugin.deleteData.mockRejectedValue(new Error('no existe'))
    await expect(huellaNativa.borrarClave('ref')).resolves.toBeUndefined()
  })
})

describe('obtenerHuella', () => {
  it('APK: nativa; navegador en desarrollo: simulada; build web: ninguna', () => {
    expect(obtenerHuella(true, false)).toBe(huellaNativa)
    expect(obtenerHuella(false, true)).toBe(huellaSimulada)
    expect(obtenerHuella(false, false)).toBeNull()
  })
})

describe('huellaSimulada y dispositivos', () => {
  it('firma con la clave guardada', async () => {
    await huellaSimulada.guardarClave('ref', btoa('Jefe'))
    await expect(huellaSimulada.disponible()).resolves.toBe(true)
    await expect(
      firmarConHuella(huellaSimulada, 'ref', 'what do ya want for nothing?', 'm'),
    ).resolves.toMatch(/^5bdcc146/)
    await huellaSimulada.borrarClave('ref')
    await expect(huellaSimulada.leerClave('ref', 'm')).rejects.toMatchObject({
      motivo: 'sin_clave',
    })
  })

  it('el dispositivo se guarda por referencia del cliente, no por documento', async () => {
    const ref = await referenciaCliente('DNI', '45678912')
    expect(ref).toMatch(/^[0-9a-f]{32}$/)
    expect(ref).not.toContain('45678912')
    dispositivos.guardar(ref, 'id-1')
    expect(dispositivos.obtener(ref)).toBe('id-1')
    expect(Object.keys(localStorage).join()).not.toContain('45678912')
    dispositivos.olvidar(ref)
    expect(dispositivos.obtener(ref)).toBeNull()
  })

  it('si localStorage no está disponible no hay dispositivo', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('bloqueado')
    })
    expect(dispositivos.obtener('ref')).toBeNull()
  })
})
