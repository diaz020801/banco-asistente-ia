import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { EntradaCodigo } from './EntradaCodigo'

function Prueba({
  alCompletar = vi.fn(),
  error,
}: {
  alCompletar?: (v: string) => void
  error?: string
}) {
  const [valor, setValor] = useState('')
  return (
    <>
      <EntradaCodigo
        etiqueta="Código TOTP"
        valor={valor}
        alCambiar={setValor}
        alCompletar={alCompletar}
        error={error}
      />
      <output data-testid="valor">{valor}</output>
    </>
  )
}

const celdas = () => screen.getAllByRole('textbox')

describe('EntradaCodigo', () => {
  it('muestra 6 celdas con su etiqueta', () => {
    render(<Prueba />)
    expect(screen.getByRole('group', { name: 'Código TOTP' })).toBeInTheDocument()
    expect(celdas()).toHaveLength(6)
  })

  it('salta de celda al escribir y avisa al completar', async () => {
    const alCompletar = vi.fn()
    render(<Prueba alCompletar={alCompletar} />)
    await userEvent.click(celdas()[0]!)
    await userEvent.keyboard('123456')
    expect(screen.getByTestId('valor')).toHaveTextContent('123456')
    expect(alCompletar).toHaveBeenCalledWith('123456')
  })

  it('ignora lo que no es dígito', async () => {
    render(<Prueba />)
    await userEvent.click(celdas()[0]!)
    await userEvent.keyboard('a1b2')
    expect(screen.getByTestId('valor')).toHaveTextContent(/^12$/)
  })

  it('borrar retrocede una celda', async () => {
    render(<Prueba />)
    await userEvent.click(celdas()[0]!)
    await userEvent.keyboard('123{Backspace}{Backspace}9')
    expect(screen.getByTestId('valor')).toHaveTextContent(/^19$/)
  })

  it('borrar en la primera celda vacía no hace nada', async () => {
    render(<Prueba />)
    await userEvent.click(celdas()[0]!)
    await userEvent.keyboard('{Backspace}')
    expect(screen.getByTestId('valor')).toHaveTextContent(/^$/)
  })

  it('no deja saltarse celdas: el foco vuelve a la primera vacía', async () => {
    render(<Prueba />)
    await userEvent.click(celdas()[4]!)
    expect(celdas()[0]).toHaveFocus()
  })

  it('acepta pegar el código completo', async () => {
    const alCompletar = vi.fn()
    render(<Prueba alCompletar={alCompletar} />)
    await userEvent.click(celdas()[0]!)
    await userEvent.paste('849 201')
    expect(alCompletar).toHaveBeenCalledWith('849201')
  })

  it('muestra el error y marca las celdas', () => {
    render(<Prueba error="Código incorrecto" />)
    expect(screen.getByRole('alert')).toHaveTextContent('Código incorrecto')
    expect(celdas()[0]).toHaveAttribute('aria-invalid', 'true')
  })
})
