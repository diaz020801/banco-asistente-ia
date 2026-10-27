import { expect, test } from '@playwright/test'
import QRCode from 'qrcode'
import { escribirCodigo, ingresar, ir } from './ayudas'

// Flujos principales de la app (F-10) en un navegador real con la API simulada por MSW.

test('login con teclado aleatorio y segundo factor, y ocultar saldos', async ({ page }) => {
  await ingresar(page)
  await expect(page.getByText('S/ 4,850.75')).toBeVisible()
  await page.getByRole('button', { name: 'Ocultar saldos' }).click()
  await expect(page.getByText('S/ 4,850.75')).toHaveCount(0)
  await page.getByRole('button', { name: 'Mostrar saldos' }).click()
  await expect(page.getByText('S/ 4,850.75')).toBeVisible()
})

test('RNF-03: el token vive solo en memoria (recargar = volver al login)', async ({ page }) => {
  await ingresar(page)
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain('jwt')
  await page.reload()
  await expect(page).toHaveURL(/\/login$/)
})

test('detalle de cuenta con movimientos', async ({ page }) => {
  await ingresar(page)
  await page.getByRole('link', { name: 'Ver movimientos' }).click()
  await expect(page.getByRole('heading', { name: 'Historial' })).toBeVisible()
  await expect(page.getByText('Compra Plaza Vea')).toBeVisible()
})

test('transferencia por CCI con titular, resumen y confirmación TOTP', async ({ page }) => {
  await ingresar(page)
  await page.getByRole('link', { name: 'Transferir' }).first().click()
  await page.getByLabel('CCI de destino').fill('00219311223344012012')
  await expect(page.getByText('Titular: Ana M*** R***')).toBeVisible()
  await page.getByLabel('Monto').fill('10')
  await page.getByRole('button', { name: 'Continuar' }).click()
  const hoja = page.getByRole('dialog', { name: 'Confirmar transferencia' })
  await expect(hoja.getByText('Saldo después')).toBeVisible()
  await escribirCodigo(page)
  await hoja.getByRole('button', { name: 'Confirmar transferencia' }).click()
  await expect(page.getByRole('heading', { name: 'Transferencia realizada' })).toBeVisible()
})

test('pagar con QR: imagen del QR → titular → monto → confirmación', async ({ page }) => {
  // El QR se genera como lo hace "Mi QR" y se lee de verdad (createImageBitmap + canvas + jsQR).
  // Sin cámara en Playwright, getUserMedia falla y la pantalla ofrece elegir una imagen.
  const png = await QRCode.toBuffer(
    'bancoamazonico://pagar?v=1&cci=00219311223344012012&moneda=PEN',
  )
  await ingresar(page)
  await ir(page, 'Operaciones')
  await page.getByRole('link', { name: /Pagar con QR/ }).click()
  await expect(page.getByText(/No pudimos usar la cámara/)).toBeVisible()
  await page.getByLabel(/Elegir imagen del QR/).setInputFiles({
    name: 'qr.png',
    mimeType: 'image/png',
    buffer: png,
  })
  await expect(page.getByText('Pago con QR: revisa el titular y digita el monto.')).toBeVisible()
  await expect(page.getByText('Titular: Ana M*** R***')).toBeVisible()
  await expect(page.getByLabel('Monto')).toBeFocused()
  await page.keyboard.type('25')
  await page.getByRole('button', { name: 'Continuar' }).click()
  await escribirCodigo(page)
  const hoja = page.getByRole('dialog', { name: 'Confirmar transferencia' })
  await hoja.getByRole('button', { name: 'Confirmar transferencia' }).click()
  await expect(page.getByRole('heading', { name: 'Transferencia realizada' })).toBeVisible()
})

test('pagar con QR: un QR ajeno al banco no abre nada', async ({ page }) => {
  await ingresar(page)
  await ir(page, 'Operaciones')
  await page.getByRole('link', { name: /Pagar con QR/ }).click()
  await page.getByLabel(/Elegir imagen del QR/).setInputFiles({
    name: 'otro.png',
    mimeType: 'image/png',
    buffer: await QRCode.toBuffer('https://ejemplo.com/pagar?monto=999'),
  })
  await expect(page.getByRole('alert')).toHaveText(
    'Este QR no es de una cuenta del Banco Amazónico.',
  )
  await expect(page).toHaveURL(/\/escanear$/)
})

test('bloqueo temporal de tarjeta con segundo factor', async ({ page }) => {
  await ingresar(page)
  await ir(page, 'Operaciones')
  await page.getByRole('button', { name: 'Bloqueo temporal de la tarjeta 7890' }).click()
  await escribirCodigo(page)
  await page.getByRole('button', { name: 'Confirmar bloqueo temporal' }).click()
  await expect(page.getByText(/quedó en bloqueo temporal/)).toBeVisible()
})

test('chat: respuesta en streaming, enmascarado y acción autorizada', async ({ page }) => {
  await ingresar(page)
  await ir(page, /Asistente IA/)
  const campo = page.getByLabel('Escribe tu consulta')
  await campo.fill('¿Cuánto tengo? mi DNI es 45678912')
  await campo.press('Enter')
  await expect(page.getByText('Tu Cuenta Simple Soles tiene S/ 4,850.75.')).toBeVisible()
  await expect(page.getByText('[DNI_1]')).toBeVisible()
  await expect(page.getByText('45678912')).toHaveCount(0)
  await campo.fill('bloquea mi tarjeta')
  await campo.press('Enter')
  await page.getByRole('button', { name: 'Autorizar con huella o código' }).click()
  await escribirCodigo(page)
  await page.getByRole('button', { name: 'Autorizar', exact: true }).click()
  await expect(page.getByText('Hecho')).toBeVisible()
})

test('chat: derivación a un asesor', async ({ page }) => {
  await ingresar(page)
  await ir(page, /Asistente IA/)
  await page.getByLabel('Escribe tu consulta').fill('quiero hablar con un asesor')
  await page.getByRole('button', { name: 'Enviar' }).click()
  await expect(page.getByText('Te atiende Martín Alvarado')).toBeVisible()
})

test('panel del asesor: clave, bandeja enmascarada, responder y cerrar', async ({ page }) => {
  await ingresar(page)
  await ir(page, 'Seguridad')
  await page.getByRole('link', { name: /Panel del asesor/ }).click()
  await page.getByLabel('Clave de asesor').fill('otra')
  await page.getByRole('button', { name: 'Entrar al panel' }).click()
  await expect(page.getByRole('alert')).toHaveText('Clave de asesor incorrecta.')
  await page.getByLabel('Clave de asesor').fill('clave-asesor-demo')
  await page.getByRole('button', { name: 'Entrar al panel' }).click()
  await page.getByRole('button', { name: /hipoteca/ }).click()
  await expect(page.getByRole('list', { name: 'Historial' }).getByText('[DNI_1]')).toBeVisible()
  await page.getByLabel('Responder al cliente').fill('Hola, soy Martín.')
  await page.getByRole('button', { name: 'Enviar' }).click()
  await expect(page.getByLabel('Responder al cliente')).toHaveValue('')
  await page.getByRole('button', { name: 'Cerrar atención' }).click()
  await expect(page.getByText('1 conversación abierta')).toBeVisible()
})

test('recordar la cuenta: la próxima vez solo se pide la clave', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Número de documento').fill('45678912')
  await page.getByLabel('N.° de tarjeta de débito').fill('4557891234567890')
  await page.getByRole('switch', { name: 'Recordar en este celular' }).check()
  const teclado = page.locator('.grid.grid-cols-3')
  for (const d of '123456') await teclado.getByRole('button', { name: d, exact: true }).click()
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
  await escribirCodigo(page)
  await expect(page.getByRole('heading', { name: 'Hola, Carlos' })).toBeVisible()
  await ir(page, 'Seguridad')
  await page.getByRole('button', { name: 'Cerrar sesión' }).click()
  await expect(page.getByText('DNI · Tarjeta •••• 7890')).toBeVisible()
  await expect(page.getByLabel('Número de documento')).toHaveCount(0)
  for (const d of '123456') await teclado.getByRole('button', { name: d, exact: true }).click()
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
  await escribirCodigo(page)
  await expect(page.getByRole('heading', { name: 'Hola, Carlos' })).toBeVisible()
})
