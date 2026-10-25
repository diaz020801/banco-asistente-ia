import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { Boton } from './Boton'
import { Chip } from './Chip'
import { HojaInferior } from './HojaInferior'
import { Icono } from './Icono'
import { Monto } from './Monto'
import { Tarjeta } from './Tarjeta'

describe('Monto', () => {
  it('se anuncia con el formato peruano', () => {
    render(<Monto valor="4850.2" moneda="PEN" tamano="hero" />)
    expect(screen.getByText('S/ 4,850.20')).toBeInTheDocument()
  })

  it('cargo en rojo con signo menos, abono en verde con signo más', () => {
    render(
      <>
        <Monto valor="184.50" moneda="PEN" tipo="cargo" />
        <Monto valor="350" moneda="USD" tipo="abono" />
      </>,
    )
    // El lector de pantalla oye el monto completo; el color está en el contenedor.
    expect(screen.getByText('-S/ 184.50').parentElement).toHaveClass('text-critico')
    expect(screen.getByText('+US$ 350.00').parentElement).toHaveClass('text-exito')
  })

  it('oculto no muestra el número', () => {
    render(<Monto valor="4850.20" moneda="PEN" oculto tamano="tarjeta" />)
    expect(screen.getByText('Saldo oculto').parentElement).toHaveTextContent('S/ ••••')
    expect(screen.queryByText(/4,850/)).not.toBeInTheDocument()
  })
})

describe('Boton', () => {
  it('ejecuta el clic', async () => {
    const clic = vi.fn()
    render(<Boton onClick={clic}>Transferir</Boton>)
    await userEvent.click(screen.getByRole('button', { name: 'Transferir' }))
    expect(clic).toHaveBeenCalledOnce()
  })

  it('cargando se deshabilita y lo anuncia', async () => {
    const clic = vi.fn()
    render(
      <Boton cargando onClick={clic} variante="secundario" ancho>
        Enviar
      </Boton>,
    )
    const boton = screen.getByRole('button', { name: 'Enviar' })
    expect(boton).toBeDisabled()
    expect(boton).toHaveAttribute('aria-busy', 'true')
    expect(boton).toHaveClass('w-full')
    await userEvent.click(boton)
    expect(clic).not.toHaveBeenCalled()
  })

  it('muestra su ícono decorativo', () => {
    render(
      <Boton icono="lock" variante="peligro">
        Bloquear
      </Boton>,
    )
    expect(screen.getByRole('button', { name: 'Bloquear' })).toHaveTextContent('lock')
  })
})

describe('Icono, Chip y Tarjeta', () => {
  it('el ícono es decorativo salvo que tenga etiqueta', () => {
    const { container } = render(
      <>
        <Icono nombre="shield" />
        <Icono nombre="fingerprint" etiqueta="Huella" relleno />
      </>,
    )
    expect(container.querySelector('[aria-hidden="true"]')).toHaveTextContent('shield')
    expect(screen.getByRole('img', { name: 'Huella' })).toHaveClass('icono-relleno')
  })

  it('el chip aplica su tono', () => {
    render(
      <Chip tono="mascara" icono="shield">
        [CCI_1]
      </Chip>,
    )
    expect(screen.getByText('[CCI_1]')).toHaveClass('text-mascara')
  })

  it('la tarjeta pasa sus props', () => {
    render(<Tarjeta data-testid="t">contenido</Tarjeta>)
    expect(screen.getByTestId('t')).toHaveTextContent('contenido')
  })
})

describe('HojaInferior', () => {
  it('cerrada no muestra nada', () => {
    render(
      <HojaInferior abierta={false} titulo="Confirmar">
        hola
      </HojaInferior>,
    )
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('abierta es un diálogo modal con título y recibe el foco', () => {
    render(
      <HojaInferior abierta titulo="Confirmar operación">
        hola
      </HojaInferior>,
    )
    const dialogo = screen.getByRole('dialog', { name: 'Confirmar operación' })
    expect(dialogo).toHaveAttribute('aria-modal', 'true')
    expect(dialogo).toHaveFocus()
  })

  it('se cierra con Escape, con el botón y tocando el fondo', async () => {
    const alCerrar = vi.fn()
    render(
      <HojaInferior abierta titulo="Confirmar" alCerrar={alCerrar}>
        hola
      </HojaInferior>,
    )
    await userEvent.keyboard('{Escape}')
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar' }))
    await userEvent.click(screen.getByRole('dialog'))
    expect(alCerrar).toHaveBeenCalledTimes(3)
    await userEvent.click(screen.getByText('hola'))
    expect(alCerrar).toHaveBeenCalledTimes(3)
  })

  it('el cancel nativo del navegador no cierra el diálogo por su cuenta', () => {
    render(
      <HojaInferior abierta titulo="Aviso">
        hola
      </HojaInferior>,
    )
    const evento = new Event('cancel', { cancelable: true })
    screen.getByRole('dialog').dispatchEvent(evento)
    expect(evento.defaultPrevented).toBe(true)
  })

  it('sin alCerrar no se puede cerrar (p. ej. aviso obligatorio)', async () => {
    render(
      <HojaInferior abierta titulo="Aviso">
        hola
      </HojaInferior>,
    )
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('button', { name: 'Cerrar' })).not.toBeInTheDocument()
    expect(screen.getByRole('dialog')).toBeInTheDocument()
  })

  it('al cerrarse devuelve el foco a donde estaba', async () => {
    const { rerender } = render(
      <>
        <button>origen</button>
        <HojaInferior abierta={false} titulo="H">
          x
        </HojaInferior>
      </>,
    )
    const origen = screen.getByRole('button', { name: 'origen' })
    origen.focus()
    rerender(
      <>
        <button>origen</button>
        <HojaInferior abierta titulo="H">
          x
        </HojaInferior>
      </>,
    )
    expect(screen.getByRole('dialog')).toHaveFocus()
    rerender(
      <>
        <button>origen</button>
        <HojaInferior abierta={false} titulo="H">
          x
        </HojaInferior>
      </>,
    )
    expect(origen).toHaveFocus()
  })
})
