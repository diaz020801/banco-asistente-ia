import type { Moneda } from '../api/tipos'

// QR para cobrar, al estilo Yape (pruebas en el celular, 26/10/2026). Lleva solo el CCI y la
// moneda de la cuenta: ni saldo ni documento. Quien lo escanea ve el titular (nombre
// parcialmente oculto) antes de digitar el monto, y la transferencia pide huella o TOTP.
// Un QR puede venir de cualquier parte: se lee con un formato estricto y se rechaza lo demás.

export interface DestinoQr {
  cci: string
  moneda: Moneda
}

const ESQUEMA = 'bancoamazonico://pagar'
const FORMATO = /^bancoamazonico:\/\/pagar\?v=1&cci=(\d{20})&moneda=(PEN|USD)$/

export function contenidoQr({ cci, moneda }: DestinoQr): string {
  return `${ESQUEMA}?v=1&cci=${cci}&moneda=${moneda}`
}

export function leerQr(texto: string): DestinoQr | null {
  const partes = FORMATO.exec(texto.trim())
  if (!partes) return null
  return { cci: partes[1]!, moneda: partes[2] as Moneda }
}
