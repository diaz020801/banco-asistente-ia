// Firma del desafío biométrico (sección 3 de docs/guia_frontend.md):
// firma = hex(HMAC-SHA256(clave = base64decode(clave_dispositivo_b64), mensaje = valor en UTF-8))

export async function firmarDesafio(claveB64: string, valor: string): Promise<string> {
  const clave = Uint8Array.from(atob(claveB64), (c) => c.charCodeAt(0))
  const k = await crypto.subtle.importKey('raw', clave, { name: 'HMAC', hash: 'SHA-256' }, false, [
    'sign',
  ])
  const firma = await crypto.subtle.sign('HMAC', k, new TextEncoder().encode(valor))
  return aHex(new Uint8Array(firma))
}

export async function resumenSha256(texto: string): Promise<string> {
  const resumen = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(texto))
  return aHex(new Uint8Array(resumen))
}

function aHex(bytes: Uint8Array): string {
  return [...bytes].map((b) => b.toString(16).padStart(2, '0')).join('')
}
