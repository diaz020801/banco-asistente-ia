import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { abrirCamara, leerArchivo, leerCuadro } from '../../lib/camara'
import { contenidoQr } from '../../lib/qr'
import { CCI_ANA } from '../../pruebas/mocks/manejadores'
import { iniciarSesionDePrueba, renderizarRuta } from '../../pruebas/utilidades'

// jsdom no tiene cámara ni canvas: se reemplaza lib/camara (lo nativo) y se prueba la pantalla.
vi.mock('../../lib/camara', () => ({
  abrirCamara: vi.fn(),
  leerCuadro: vi.fn(),
  leerArchivo: vi.fn(),
}))

const QR_ANA = contenidoQr({ cci: CCI_ANA, moneda: 'PEN' })
const detener = vi.fn()

function abrir() {
  iniciarSesionDePrueba()
  return renderizarRuta('/escanear')
}

beforeEach(() => {
  vi.mocked(abrirCamara).mockResolvedValue(detener)
  vi.mocked(leerCuadro).mockReturnValue(null)
  detener.mockClear()
})

describe('pagar con QR', () => {
  it('al leer un QR del banco abre la transferencia con ese CCI y apaga la cámara', async () => {
    vi.mocked(leerCuadro).mockReturnValue(QR_ANA)
    const { router } = abrir()
    await waitFor(() => expect(router.state.location.pathname).toBe('/transferir'))
    expect(router.state.location.search).toBe(`?cci=${CCI_ANA}&moneda=PEN`)
    await waitFor(() => expect(detener).toHaveBeenCalled())
  })

  it('un QR que no es del banco no abre nada y lo avisa', async () => {
    vi.mocked(leerCuadro).mockReturnValue('https://ejemplo.com/pagar')
    const { router } = abrir()
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Este QR no es de una cuenta del Banco Amazónico.',
    )
    expect(router.state.location.pathname).toBe('/escanear')
  })

  it('sin permiso de cámara ofrece elegir una imagen', async () => {
    vi.mocked(abrirCamara).mockRejectedValue(new DOMException('denegado', 'NotAllowedError'))
    abrir()
    expect(await screen.findByText(/No pudimos usar la cámara/)).toBeInTheDocument()
    expect(screen.getByLabelText(/Elegir imagen del QR/)).toBeInTheDocument()
  })

  it('lee el QR de una imagen de la galería', async () => {
    vi.mocked(abrirCamara).mockRejectedValue(new Error('sin cámara'))
    vi.mocked(leerArchivo).mockResolvedValue(QR_ANA)
    const { router } = abrir()
    const imagen = new File(['png'], 'qr.png', { type: 'image/png' })
    await userEvent.upload(screen.getByLabelText(/Elegir imagen del QR/), imagen)
    await waitFor(() => expect(router.state.location.pathname).toBe('/transferir'))
    expect(leerArchivo).toHaveBeenCalledWith(imagen)
  })

  it.each([
    [null, 'No encontramos un código QR en esa imagen.'],
    ['error', 'No pudimos abrir esa imagen.'],
  ])('imagen sin QR o ilegible (%s)', async (lectura, aviso) => {
    vi.mocked(abrirCamara).mockRejectedValue(new Error('sin cámara'))
    if (lectura === 'error') vi.mocked(leerArchivo).mockRejectedValue(new Error('formato'))
    else vi.mocked(leerArchivo).mockResolvedValue(null)
    abrir()
    const imagen = new File(['x'], 'foto.jpg', { type: 'image/jpeg' })
    await userEvent.upload(screen.getByLabelText(/Elegir imagen del QR/), imagen)
    expect(await screen.findByRole('alert')).toHaveTextContent(aviso)
  })
})
