import { afterEach, describe, expect, it, vi } from 'vitest'
import { abrirCamara, leerCuadro } from './camara'

describe('cámara para leer QR', () => {
  afterEach(() => {
    Reflect.deleteProperty(navigator, 'mediaDevices')
  })

  it('pide la cámara trasera sin audio y la apaga al terminar', async () => {
    const pista = { stop: vi.fn() }
    const flujo = { getTracks: () => [pista] } as unknown as MediaStream
    const getUserMedia = vi.fn().mockResolvedValue(flujo)
    Object.defineProperty(navigator, 'mediaDevices', {
      value: { getUserMedia },
      configurable: true,
    })
    const video = document.createElement('video')
    const reproducir = vi.spyOn(video, 'play').mockResolvedValue(undefined)

    const detener = await abrirCamara(video)
    expect(getUserMedia).toHaveBeenCalledWith({
      video: { facingMode: 'environment' },
      audio: false,
    })
    expect(video.srcObject).toBe(flujo)
    expect(reproducir).toHaveBeenCalled()

    detener()
    expect(pista.stop).toHaveBeenCalled()
    expect(video.srcObject).toBeNull()
  })

  it('si el permiso se niega, el error llega a la pantalla', async () => {
    const negado = new DOMException('denegado', 'NotAllowedError')
    Object.defineProperty(navigator, 'mediaDevices', {
      value: { getUserMedia: vi.fn().mockRejectedValue(negado) },
      configurable: true,
    })
    await expect(abrirCamara(document.createElement('video'))).rejects.toBe(negado)
  })

  it('un video sin cuadros todavía no se lee', () => {
    expect(leerCuadro(document.createElement('video'))).toBeNull()
  })
})
