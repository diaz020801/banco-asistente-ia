import jsQR from 'jsqr'
import QRCode from 'qrcode'
import { describe, expect, it } from 'vitest'
import { contenidoQr, leerQr } from './qr'

const CCI = '00219345678912035035'

describe('QR para cobrar', () => {
  it('ida y vuelta: lo que genera la app lo lee la app', () => {
    const texto = contenidoQr({ cci: CCI, moneda: 'PEN' })
    expect(texto).toBe(`bancoamazonico://pagar?v=1&cci=${CCI}&moneda=PEN`)
    expect(leerQr(texto)).toEqual({ cci: CCI, moneda: 'PEN' })
    expect(leerQr(`  ${contenidoQr({ cci: CCI, moneda: 'USD' })}\n`)?.moneda).toBe('USD')
  })

  it.each([
    ['otro QR cualquiera', 'https://ejemplo.com'],
    ['CCI incompleto', 'bancoamazonico://pagar?v=1&cci=0021934567&moneda=PEN'],
    ['moneda desconocida', `bancoamazonico://pagar?v=1&cci=${CCI}&moneda=EUR`],
    ['versión desconocida', `bancoamazonico://pagar?v=2&cci=${CCI}&moneda=PEN`],
    ['campos de más (monto)', `bancoamazonico://pagar?v=1&cci=${CCI}&moneda=PEN&monto=999`],
    ['texto vacío', ''],
  ])('rechaza %s', (_, texto) => {
    expect(leerQr(texto)).toBeNull()
  })
})

describe('el QR dibujado se puede leer', () => {
  // Lo mismo que hacen "Mi QR" (qrcode) y "Pagar con QR" (jsQR), con los píxeles en memoria.
  function pixeles(texto: string, escala = 4, margen = 4) {
    const { modules } = QRCode.create(texto, { errorCorrectionLevel: 'M' })
    const lado = (modules.size + margen * 2) * escala
    const datos = new Uint8ClampedArray(lado * lado * 4).fill(255)
    for (let y = 0; y < lado; y++) {
      for (let x = 0; x < lado; x++) {
        const fila = Math.floor(y / escala) - margen
        const columna = Math.floor(x / escala) - margen
        const dentro = fila >= 0 && columna >= 0 && fila < modules.size && columna < modules.size
        if (dentro && modules.get(fila, columna))
          datos.fill(0, (y * lado + x) * 4, (y * lado + x) * 4 + 3)
      }
    }
    return { datos, lado }
  }

  it('qrcode → jsQR devuelve el mismo destino', () => {
    const texto = contenidoQr({ cci: CCI, moneda: 'USD' })
    const { datos, lado } = pixeles(texto)
    const leido = jsQR(datos, lado, lado)
    expect(leido?.data).toBe(texto)
    expect(leerQr(leido!.data)).toEqual({ cci: CCI, moneda: 'USD' })
  })
})
