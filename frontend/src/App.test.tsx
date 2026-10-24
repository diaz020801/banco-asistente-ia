import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import { App } from './App'

it('la app arranca con el router y TanStack Query', () => {
  render(<App />)
  expect(screen.getByRole('heading', { name: 'Banco Amazónico' })).toBeInTheDocument()
})
