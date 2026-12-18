import { expect, type Page } from '@playwright/test'

// Ingreso con los datos simulados de MSW (src/pruebas/mocks/manejadores.ts): cualquier clave y
// cualquier código TOTP pasan; lo que se prueba es el recorrido de la app.
export async function ingresar(pagina: Page) {
  await pagina.goto('/login')
  await pagina.getByLabel('Número de documento').fill('45678912')
  await pagina.getByLabel('N.° de tarjeta de débito').fill('4557891234567890')
  const teclado = pagina.locator('.grid.grid-cols-3')
  for (const d of '123456') await teclado.getByRole('button', { name: d, exact: true }).click()
  await pagina.getByRole('button', { name: 'Iniciar sesión' }).click()
  await escribirCodigo(pagina)
  await expect(pagina.getByRole('heading', { name: 'Hola, Carlos' })).toBeVisible()
}

export async function escribirCodigo(pagina: Page, codigo = '849201') {
  await pagina.getByLabel('Dígito 1 de 6').click()
  await pagina.keyboard.type(codigo)
}

export const ir = (pagina: Page, destino: RegExp | string) =>
  pagina
    .getByRole('navigation', { name: 'Navegación principal' })
    .getByRole('link', { name: destino })
    .click()
