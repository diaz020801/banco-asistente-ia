// MSW en el navegador: solo en desarrollo con VITE_MOCKS=1 (pruebas Playwright sin backend).
import { setupWorker } from 'msw/browser'
import { manejadores } from './manejadores'

export async function iniciarMocks(): Promise<void> {
  await setupWorker(...manejadores).start({ onUnhandledFrame: 'bypass', quiet: true })
}
