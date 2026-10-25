import '@fontsource/space-grotesk/500.css'
import '@fontsource/space-grotesk/600.css'
import '@fontsource/space-grotesk/700.css'
import '@fontsource/hanken-grotesk/400.css'
import '@fontsource/hanken-grotesk/500.css'
import '@fontsource/hanken-grotesk/600.css'
import '@fontsource/hanken-grotesk/700.css'
import '@fontsource/jetbrains-mono/400.css'
import '@fontsource/jetbrains-mono/500.css'
import '@fontsource-variable/material-symbols-outlined/fill.css'
import './estilos.css'

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App'

// Pruebas e2e sin backend: MSW intercepta la API. Fuera de desarrollo este bloque no existe.
async function prepararMocks() {
  if (import.meta.env.DEV && import.meta.env.MODE === 'mocks') {
    const { iniciarMocks } = await import('./pruebas/mocks/navegador')
    await iniciarMocks()
  }
}

void prepararMocks().then(() =>
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <App />
    </StrictMode>,
  ),
)
