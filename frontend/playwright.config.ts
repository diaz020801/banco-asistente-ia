import { defineConfig, devices } from '@playwright/test'

// Pruebas e2e (F-10). Proyecto "mocks": la app con MSW en el navegador (sin backend, repetible).
// Proyecto "real": humo contra el backend real (opcional, ver e2e/real.spec.ts).
const PUERTO_MOCKS = 5174

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  expect: { timeout: 8_000 },
  fullyParallel: true,
  reporter: [['list'], ['json', { outputFile: 'e2e-resultados/resultados.json' }]],
  use: {
    ...devices['Pixel 7'],
    // El Chrome instalado en la laptop: no hace falta descargar navegadores.
    channel: 'chrome',
    baseURL: `http://localhost:${PUERTO_MOCKS}`,
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'mocks', testIgnore: /real\.spec\.ts/ },
    { name: 'real', testMatch: /real\.spec\.ts/, use: { baseURL: 'http://localhost:5173' } },
  ],
  webServer: {
    command: `npx vite --mode mocks --port ${PUERTO_MOCKS} --strictPort`,
    url: `http://localhost:${PUERTO_MOCKS}/login`,
    reuseExistingServer: !process.env.CI,
  },
})
