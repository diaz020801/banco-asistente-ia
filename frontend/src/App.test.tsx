import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import { App } from './App'

it('la app arranca con el router y TanStack Query (sin sesión: login)', async () => {
  render(<App />)
  expect(await screen.findByRole('heading', { name: 'Banco Amazónico' })).toBeInTheDocument()
})
