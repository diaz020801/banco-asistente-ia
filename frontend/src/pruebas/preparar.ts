import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterAll, afterEach, beforeAll } from 'vitest'
import { sesion } from '../api/sesion'
import { servidor } from './mocks/servidor'

beforeAll(() => servidor.listen({ onUnhandledFrame: 'error' }))
afterEach(() => {
  cleanup()
  servidor.resetHandlers()
  sesion.cerrar('salida')
  localStorage.clear()
})
afterAll(() => servidor.close())
