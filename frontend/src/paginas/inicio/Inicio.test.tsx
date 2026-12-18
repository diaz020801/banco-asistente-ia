import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { api, POSICION } from '../../pruebas/mocks/manejadores'
import { servidor } from '../../pruebas/mocks/servidor'
import { iniciarSesionDePrueba, renderizarRuta } from '../../pruebas/utilidades'

function abrirInicio() {
  iniciarSesionDePrueba()
  return renderizarRuta('/inicio')
}

const seccion = (nombre: string) => screen.getByRole('region', { name: nombre })

describe('posición consolidada (F-03)', () => {
  it('saluda con el primer nombre', async () => {
    abrirInicio()
    expect(await screen.findByRole('heading', { name: 'Hola, Carlos' })).toBeInTheDocument()
  })

  it('la cuenta en soles es la principal aunque la API la mande segunda', async () => {
    abrirInicio()
    await screen.findByText('Cuenta Simple Soles')
    const cuentas = seccion('Tus cuentas')
    const nombres = within(cuentas)
      .getAllByRole('heading', { level: 3 })
      .map((h) => h.textContent)
    expect(nombres).toEqual(['Cuenta Simple Soles'])
    expect(within(cuentas).getByText('Principal')).toBeInTheDocument()
    expect(within(cuentas).getByText('S/ 4,850.75')).toBeInTheDocument()
    expect(within(cuentas).getByText('US$ 1,200.00')).toBeInTheDocument()
  })

  it('muestra el CCI agrupado y lo copia completo', async () => {
    const escribir = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText: escribir },
      configurable: true,
    })
    abrirInicio()
    expect(await screen.findByText('002-193-456789120000-35')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Copiar CCI' }))
    expect(escribir).toHaveBeenCalledWith('00219345678912000035')
    expect(screen.getByRole('button', { name: 'Copiado' })).toBeInTheDocument()
  })

  it('si no se puede copiar no rompe nada', async () => {
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText: vi.fn().mockRejectedValue(new Error('sin permiso')) },
      configurable: true,
    })
    abrirInicio()
    await userEvent.click(await screen.findByRole('button', { name: 'Copiar CCI' }))
    expect(screen.getByRole('button', { name: 'Copiar CCI' })).toBeInTheDocument()
  })

  it('ocultar saldos oculta cuentas y movimientos, y se recuerda', async () => {
    const { unmount } = abrirInicio()
    await screen.findByText('S/ 4,850.75')
    await screen.findByText('Compra Plaza Vea')
    await userEvent.click(screen.getByRole('button', { name: 'Ocultar saldos' }))
    expect(screen.queryByText('S/ 4,850.75')).not.toBeInTheDocument()
    expect(screen.queryByText('-S/ 184.50')).not.toBeInTheDocument()
    expect(screen.getAllByText('Saldo oculto').length).toBeGreaterThanOrEqual(7)
    expect(screen.getByRole('button', { name: 'Mostrar saldos' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    unmount()

    renderizarRuta('/inicio')
    expect(await screen.findByRole('button', { name: 'Mostrar saldos' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Mostrar saldos' }))
    expect(await screen.findByText('S/ 4,850.75')).toBeInTheDocument()
  })

  it('los últimos 5 movimientos de todas las cuentas, del más reciente, cada uno en su moneda', async () => {
    abrirInicio()
    await screen.findByText('Compra Plaza Vea')
    const movimientos = within(seccion('Últimos movimientos')).getAllByRole('listitem')
    expect(movimientos.map((m) => m.querySelector('span.truncate')?.textContent)).toEqual([
      'Compra Plaza Vea',
      'Pago de haberes',
      'Depósito en ventanilla',
      'Pago Sedapal',
      'Retiro cajero',
    ])
    expect(within(movimientos[2]!).getByText('+US$ 100.00')).toBeInTheDocument()
    expect(within(movimientos[0]!).getByText('-S/ 184.50')).toBeInTheDocument()
  })

  it('"Ver todos" lleva al detalle de la cuenta principal', async () => {
    const { router } = abrirInicio()
    await userEvent.click(await screen.findByRole('link', { name: 'Ver todos' }))
    expect(router.state.location.pathname).toBe('/cuentas/c-pen')
  })

  it('sin movimientos lo dice', async () => {
    servidor.use(http.get(api('/cuentas/:id/movimientos'), () => HttpResponse.json([])))
    abrirInicio()
    expect(await screen.findByText('Aún no tienes movimientos.')).toBeInTheDocument()
  })

  it('si fallan los movimientos se puede reintentar', async () => {
    servidor.use(
      http.get(api('/cuentas/:id/movimientos'), () => HttpResponse.json({}, { status: 500 }), {
        once: true,
      }),
    )
    abrirInicio()
    const alerta = await within(
      await screen.findByRole('region', { name: 'Últimos movimientos' }),
    ).findByRole('alert')
    await userEvent.click(within(alerta).getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText('Compra Plaza Vea')).toBeInTheDocument()
  })

  it('si falla la posición muestra el error y reintenta', async () => {
    servidor.use(http.get(api('/cuentas'), () => HttpResponse.error(), { once: true }))
    abrirInicio()
    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo conectar')
    await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText('Cuenta Simple Soles')).toBeInTheDocument()
  })

  it('sin cuentas lo dice', async () => {
    servidor.use(http.get(api('/cuentas'), () => HttpResponse.json({ ...POSICION, cuentas: [] })))
    abrirInicio()
    expect(await screen.findByText('No tienes cuentas activas.')).toBeInTheDocument()
  })

  it('accesos rápidos solo a funciones que existen', async () => {
    abrirInicio()
    const accesos = await screen.findByRole('region', { name: 'Operaciones frecuentes' })
    expect(
      within(accesos)
        .getAllByRole('link')
        .map((a) => a.textContent),
    ).toEqual([
      'sync_altTransferir',
      'smart_toyAsistente IA',
      'credit_card_offBloquear tarjeta',
      'fingerprintHuella y seguridad',
    ])
  })

  it('el detalle de una cuenta compacta se abre al tocarla', async () => {
    const { router } = abrirInicio()
    await userEvent.click(await screen.findByRole('link', { name: /Cuenta Simple Dólares/ }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/cuentas/c-usd'))
  })
})

describe('mi QR para cobrar', () => {
  it('muestra el QR de la cuenta con su CCI y se cierra', async () => {
    abrirInicio()
    await userEvent.click(await screen.findByRole('button', { name: 'Mostrar mi QR para cobrar' }))
    const hoja = await screen.findByRole('dialog', { name: 'Mi QR para cobrar' })
    const imagen = await within(hoja).findByRole('img', { name: /Código QR de tu Cuenta Simple/ })
    const svg = decodeURIComponent(imagen.getAttribute('src')!.split(',')[1]!)
    expect(svg).toContain('<svg')
    expect(within(hoja).getByText(/CCI 002-193-456789120000-35/)).toBeInTheDocument()
    expect(within(hoja).getByText(/ni tu saldo ni tus datos personales/)).toBeInTheDocument()
    await userEvent.click(within(hoja).getByRole('button', { name: 'Listo' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })
})
