import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'
import QRCode from 'qrcode'

const CARPETA = 'e2e-resultados/axe'
import { escribirCodigo, ingresar, ir } from './ayudas'

// Accesibilidad (F-10): axe-core con las reglas WCAG 2.1 A y AA en cada pantalla y en los estados
// importantes (hoja de confirmación, chat con una acción, panel del asesor).
const ETIQUETAS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']

interface Resultado {
  pantalla: string
  reglas: number
  violaciones: { id: string; impacto: string | null | undefined; nodos: number; ayuda: string }[]
}

async function revisar(pagina: Page, pantalla: string) {
  // Las animaciones de entrada pueden dejar colores a medio camino: se espera a que terminen.
  await pagina.waitForTimeout(400)
  const analisis = await new AxeBuilder({ page: pagina }).withTags(ETIQUETAS).analyze()
  const violaciones = analisis.violations.map((v) => ({
    id: v.id,
    impacto: v.impact,
    nodos: v.nodes.length,
    ayuda: `${v.help} → ${v.nodes
      .map((n) => n.target.join(' '))
      .slice(0, 3)
      .join(' | ')}`,
  }))
  // Un archivo por pantalla: si una prueba falla, Playwright reinicia el proceso y se perdería
  // lo acumulado en memoria.
  const resultado: Resultado = {
    pantalla,
    reglas: analisis.passes.length + violaciones.length,
    violaciones,
  }
  mkdirSync(CARPETA, { recursive: true })
  writeFileSync(
    `${CARPETA}/${pantalla.replace(/[^\p{L}\p{N}]+/gu, '-')}.json`,
    JSON.stringify(resultado),
  )
  expect.soft(violaciones, pantalla).toEqual([])
}

test('login y segundo factor', async ({ page }) => {
  await page.goto('/login')
  await expect(page.getByRole('button', { name: '7' })).toBeVisible()
  await revisar(page, 'Login (teclado aleatorio)')
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
  await revisar(page, 'Login con errores de validación')
  await page.getByLabel('Número de documento').fill('45678912')
  await page.getByLabel('N.° de tarjeta de débito').fill('4557891234567890')
  for (const d of '123456') {
    await page.locator('.grid.grid-cols-3').getByRole('button', { name: d, exact: true }).click()
  }
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
  await expect(page.getByText('Segundo factor')).toBeVisible()
  await revisar(page, 'Segundo factor (TOTP)')
})

test('login con cuenta recordada y cuentas guardadas', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Número de documento').fill('45678912')
  await page.getByLabel('N.° de tarjeta de débito').fill('4557891234567890')
  await page.getByRole('switch', { name: 'Recordar en este celular' }).check()
  await revisar(page, 'Login (recordar activado)')
  for (const d of '123456') {
    await page.locator('.grid.grid-cols-3').getByRole('button', { name: d, exact: true }).click()
  }
  await page.getByRole('button', { name: 'Iniciar sesión' }).click()
  await escribirCodigo(page)
  await expect(page.getByRole('heading', { name: 'Hola, Carlos' })).toBeVisible()
  await ir(page, 'Seguridad')
  await page.getByRole('button', { name: 'Cerrar sesión' }).click()
  await expect(page.getByText('DNI · Tarjeta •••• 7890')).toBeVisible()
  await revisar(page, 'Login con cuenta recordada')
  await page.getByRole('button', { name: 'Cambiar' }).click()
  await expect(page.getByRole('dialog', { name: 'Cuentas guardadas' })).toBeVisible()
  await revisar(page, 'Cuentas guardadas')
})

test('inicio, movimientos, operaciones y seguridad', async ({ page }) => {
  await ingresar(page)
  await expect(page.getByText('Compra Plaza Vea')).toBeVisible()
  await revisar(page, 'Inicio (posición consolidada)')
  await page.getByRole('link', { name: 'Ver movimientos' }).click()
  await expect(page.getByRole('heading', { name: 'Historial' })).toBeVisible()
  await revisar(page, 'Detalle de cuenta')
  await ir(page, 'Operaciones')
  await expect(page.getByText('Activa')).toBeVisible()
  await revisar(page, 'Operaciones (tarjetas)')
  await page.getByRole('button', { name: 'Bloqueo temporal de la tarjeta 7890' }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await revisar(page, 'Hoja de confirmación (bloqueo)')
  await page.keyboard.press('Escape')
  await ir(page, 'Seguridad')
  await revisar(page, 'Seguridad (activar huella)')
})

test('transferencia', async ({ page }) => {
  await ingresar(page)
  await page.getByRole('link', { name: 'Transferir' }).first().click()
  await page.getByLabel('CCI de destino').fill('00219311223344012012')
  await expect(page.getByText('Titular: Ana M*** R***')).toBeVisible()
  await revisar(page, 'Transferir (formulario)')
  await page.getByLabel('Monto').fill('10')
  await page.getByRole('button', { name: 'Continuar' }).click()
  await revisar(page, 'Hoja de confirmación (transferencia)')
  await escribirCodigo(page)
  await page.getByRole('dialog').getByRole('button', { name: 'Confirmar transferencia' }).click()
  await expect(page.getByRole('heading', { name: 'Transferencia realizada' })).toBeVisible()
  await revisar(page, 'Transferencia realizada')
})

test('QR: mi QR para cobrar, pagar con QR y transferencia desde un QR', async ({ page }) => {
  await ingresar(page)
  await page.getByRole('button', { name: 'Mostrar mi QR para cobrar' }).first().click()
  await expect(page.getByRole('img', { name: /Código QR de tu/ })).toBeVisible()
  await revisar(page, 'Mi QR para cobrar')
  await page.getByRole('button', { name: 'Listo' }).click()
  await ir(page, 'Operaciones')
  await page.getByRole('link', { name: /Pagar con QR/ }).click()
  await expect(page.getByText(/No pudimos usar la cámara/)).toBeVisible()
  await revisar(page, 'Pagar con QR (sin cámara)')
  const subir = async (texto: string) =>
    page.getByLabel(/Elegir imagen del QR/).setInputFiles({
      name: 'qr.png',
      mimeType: 'image/png',
      buffer: await QRCode.toBuffer(texto),
    })
  await subir('https://ejemplo.com')
  await expect(page.getByRole('alert')).toBeVisible()
  await revisar(page, 'Pagar con QR (QR ajeno)')
  await subir('bancoamazonico://pagar?v=1&cci=00219311223344012012&moneda=PEN')
  await expect(page.getByText('Titular: Ana M*** R***')).toBeVisible()
  await revisar(page, 'Transferir desde un QR')
})

test('chat con el asistente', async ({ page }) => {
  await ingresar(page)
  await ir(page, /Asistente IA/)
  await expect(page.getByText('Asistente IA Amazónico')).toBeVisible()
  await revisar(page, 'Chat (bienvenida)')
  const campo = page.getByLabel('Escribe tu consulta')
  await campo.fill('¿Cuánto tengo? mi DNI es 45678912')
  await campo.press('Enter')
  await expect(page.getByText('Tu Cuenta Simple Soles tiene S/ 4,850.75.')).toBeVisible()
  await campo.fill('bloquea mi tarjeta')
  await campo.press('Enter')
  await expect(page.getByText('Requiere tu autorización')).toBeVisible()
  await revisar(page, 'Chat con respuesta, enmascarado y acción')
  await campo.fill('quiero un asesor')
  await campo.press('Enter')
  await expect(page.getByText('Te atiende Martín Alvarado')).toBeVisible()
  await revisar(page, 'Chat derivado a un asesor')
})

test('panel del asesor', async ({ page }) => {
  await ingresar(page)
  await ir(page, 'Seguridad')
  await page.getByRole('link', { name: /Panel del asesor/ }).click()
  await revisar(page, 'Panel del asesor (clave)')
  await page.getByLabel('Clave de asesor').fill('clave-asesor-demo')
  await page.getByRole('button', { name: 'Entrar al panel' }).click()
  await expect(page.getByText('1 conversación abierta')).toBeVisible()
  await revisar(page, 'Panel del asesor (bandeja)')
  await page.getByRole('button', { name: /hipoteca/ }).click()
  await revisar(page, 'Panel del asesor (conversación)')
})
