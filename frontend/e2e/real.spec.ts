import { expect, test } from '@playwright/test'
import { createHmac } from 'node:crypto'

// Humo contra el backend REAL (uvicorn o Caddy) con la app en http://localhost:5173 (npm run dev).
// Opcional: se omite si no están las variables del cliente de prueba. En PowerShell:
//   $env:E2E_TIPO="CE"; $env:E2E_DOCUMENTO="001234567"; $env:E2E_TARJETA="4557897777987650"
//   $env:E2E_CLAVE="123456"; $env:E2E_TOTP_SECRETO="<secreto del cliente>"; npm run e2e:real
const { E2E_TIPO = 'DNI', E2E_DOCUMENTO, E2E_TARJETA, E2E_CLAVE, E2E_TOTP_SECRETO } = process.env

test.skip(!E2E_TOTP_SECRETO, 'Sin E2E_TOTP_SECRETO: se omite la prueba contra el backend real')

function base32(texto: string): Buffer {
  const alfabeto = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'
  const bits = [...texto.replace(/=+$/, '')]
    .map((c) => alfabeto.indexOf(c).toString(2).padStart(5, '0'))
    .join('')
  return Buffer.from(bits.match(/.{8}/g)!.map((b) => parseInt(b, 2)))
}

// RFC 6238, igual que Google Authenticator.
function codigoTotp(secreto: string): string {
  const contador = Buffer.alloc(8)
  contador.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)))
  const h = createHmac('sha1', base32(secreto)).update(contador).digest()
  const o = h[h.length - 1]! & 0xf
  return String((h.readUInt32BE(o) & 0x7fffffff) % 1e6).padStart(6, '0')
}

test('login con TOTP y consulta de saldo por el chat', async ({ page }) => {
  test.setTimeout(90_000)
  await page.goto('/login')
  await page.getByText(E2E_TIPO === 'CE' ? 'C.E.' : E2E_TIPO, { exact: true }).click()
  await page.getByLabel('Número de documento').fill(E2E_DOCUMENTO!)
  await page.getByLabel('N.° de tarjeta de débito').fill(E2E_TARJETA!)
  const teclado = page.locator('.grid.grid-cols-3')
  for (const d of E2E_CLAVE!) await teclado.getByRole('button', { name: d, exact: true }).click()
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
  await expect(page.getByText('Segundo factor')).toBeVisible()
  const totp = page.getByRole('tab', { name: 'Código TOTP' })
  if (await totp.count()) await totp.click()
  // El backend no acepta dos veces el mismo código: se espera al siguiente periodo de 30 s.
  await page.waitForTimeout(30_000 - (Date.now() % 30_000) + 1_500)
  await page.getByLabel('Dígito 1 de 6').click()
  await page.keyboard.type(codigoTotp(E2E_TOTP_SECRETO!))
  await expect(page.getByText('Tus cuentas')).toBeVisible()

  await page
    .getByRole('navigation', { name: 'Navegación principal' })
    .getByRole('link', { name: /Asistente IA/ })
    .click()
  await page.getByLabel('Escribe tu consulta').fill('¿Cuánto tengo en mi cuenta?')
  await page.getByRole('button', { name: 'Enviar' }).click()
  await expect(page.getByText(/Saldo disponible/)).toBeVisible({ timeout: 20_000 })
  await expect(page.getByText(/consultar_saldo/)).toBeVisible()
})
