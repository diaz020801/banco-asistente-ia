import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { buscarActualizacion, codigoDeVersion, URL_ULTIMA_VERSION } from '../lib/actualizacion'
import { servidor } from '../pruebas/mocks/servidor'
import { AvisoActualizacion } from './AvisoActualizacion'

const APK = 'https://github.com/diaz020801/banco-asistente-ia/releases/download/v1.0.7/app.apk'

function publicar(versionCode: number, extra: object = {}) {
  servidor.use(
    http.get(URL_ULTIMA_VERSION, () =>
      HttpResponse.json({
        tag_name: `v1.0.${versionCode}`,
        body: `## What's Changed\n\nversionCode: ${versionCode}`,
        assets: [
          { name: 'SHA256SUMS.txt', browser_download_url: `${APK}.sha256` },
          { name: 'banco-amazonico.apk', browser_download_url: APK },
        ],
        ...extra,
      }),
    ),
  )
}

describe('versión nueva del APK', () => {
  it('lee el versionCode de las notas del Release', () => {
    expect(codigoDeVersion('Cambios\n\nversionCode: 12')).toBe(12)
    expect(codigoDeVersion('sin número')).toBe(0)
    expect(codigoDeVersion(null)).toBe(0)
  })

  it('avisa si el Release es más nuevo y enlaza al APK', async () => {
    publicar(7)
    render(<AvisoActualizacion versionActual={5} />)
    expect(await screen.findByRole('status')).toHaveTextContent('Hay una versión nueva')
    expect(screen.getByText('(v1.0.7)')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Actualizar' })).toHaveAttribute('href', APK)
  })

  it('"Más tarde" oculta el aviso', async () => {
    publicar(7)
    render(<AvisoActualizacion versionActual={5} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Más tarde' }))
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('no avisa si la app ya tiene esa versión o una posterior', async () => {
    publicar(7)
    expect(await buscarActualizacion(7)).toBeNull()
    expect(await buscarActualizacion(8)).toBeNull()
  })

  it('una app compilada fuera de la CD (versión 0) no consulta nada', async () => {
    let consultas = 0
    servidor.use(
      http.get(URL_ULTIMA_VERSION, () => {
        consultas++
        return HttpResponse.json({})
      }),
    )
    render(<AvisoActualizacion versionActual={0} />)
    await new Promise((r) => setTimeout(r, 50))
    expect(consultas).toBe(0)
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it.each([
    ['sin APK adjunto', () => publicar(7, { assets: [] })],
    ['respuesta con otro formato', () => publicar(7, { tag_name: 3 })],
    [
      'GitHub no responde bien',
      () =>
        servidor.use(http.get(URL_ULTIMA_VERSION, () => new HttpResponse(null, { status: 403 }))),
    ],
    ['sin conexión', () => servidor.use(http.get(URL_ULTIMA_VERSION, () => HttpResponse.error()))],
  ])('no muestra nada si hay un problema: %s', async (_caso, preparar) => {
    preparar()
    expect(await buscarActualizacion(5)).toBeNull()
  })

  it('si la pantalla se cierra antes de la respuesta, no actualiza el estado', async () => {
    publicar(7)
    const { unmount } = render(<AvisoActualizacion versionActual={5} />)
    unmount()
    await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument())
  })
})
