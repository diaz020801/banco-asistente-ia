import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { sesion } from '../api/sesion'
import { dispositivos, ErrorHuella, huellaSimulada } from '../lib/huella'
import { api, DISPOSITIVO } from '../pruebas/mocks/manejadores'
import { servidor } from '../pruebas/mocks/servidor'
import { iniciarSesionDePrueba, renderizarRuta } from '../pruebas/utilidades'

const REF = 'ref-cliente'

describe('Seguridad: activar la huella en este celular', () => {
  it('registra el dispositivo con TOTP y guarda la clave protegida', async () => {
    let cuerpo: unknown
    servidor.use(
      http.post(api('/auth/dispositivos'), async ({ request }) => {
        cuerpo = await request.json()
        return HttpResponse.json(DISPOSITIVO, { status: 201 })
      }),
    )
    iniciarSesionDePrueba(REF)
    renderizarRuta('/seguridad')
    await userEvent.click(await screen.findByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('849201')
    await userEvent.click(screen.getByRole('button', { name: 'Activar huella' }))
    expect(await screen.findByText('Activa')).toBeInTheDocument()
    expect(cuerpo).toEqual({ nombre: 'Mi celular', codigo_totp: '849201' })
    expect(dispositivos.obtener(REF)).toBe(DISPOSITIVO.id_dispositivo)
    await expect(huellaSimulada.leerClave(REF, 'm')).resolves.toBe(
      DISPOSITIVO.clave_dispositivo_b64,
    )
  })

  it('código TOTP incorrecto: muestra el error y no guarda nada', async () => {
    servidor.use(
      http.post(api('/auth/dispositivos'), () =>
        HttpResponse.json({ detail: 'Código incorrecto' }, { status: 403 }),
      ),
    )
    iniciarSesionDePrueba(REF)
    renderizarRuta('/seguridad')
    await userEvent.click(await screen.findByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('000000')
    await userEvent.click(screen.getByRole('button', { name: 'Activar huella' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Código incorrecto')
    expect(dispositivos.obtener(REF)).toBeNull()
  })

  it('si la huella no guarda la clave lo explica', async () => {
    vi.spyOn(huellaSimulada, 'guardarClave').mockRejectedValueOnce(new ErrorHuella('cancelada'))
    iniciarSesionDePrueba(REF)
    renderizarRuta('/seguridad')
    await userEvent.click(await screen.findByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('849201')
    await userEvent.click(screen.getByRole('button', { name: 'Activar huella' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo guardar la clave')
  })

  it('el nombre es obligatorio', async () => {
    iniciarSesionDePrueba(REF)
    renderizarRuta('/seguridad')
    await userEvent.clear(await screen.findByLabelText('Nombre del dispositivo'))
    await userEvent.click(screen.getByLabelText('Dígito 1 de 6'))
    await userEvent.keyboard('849201')
    expect(screen.getByRole('button', { name: 'Activar huella' })).toBeDisabled()
  })

  it('desactivar borra el dispositivo y la clave de este celular', async () => {
    dispositivos.guardar(REF, 'id-1')
    await huellaSimulada.guardarClave(REF, 'clave')
    iniciarSesionDePrueba(REF)
    renderizarRuta('/seguridad')
    await userEvent.click(await screen.findByRole('button', { name: 'Desactivar en este celular' }))
    expect(screen.getByRole('button', { name: 'Activar huella' })).toBeInTheDocument()
    expect(dispositivos.obtener(REF)).toBeNull()
    await expect(huellaSimulada.leerClave(REF, 'm')).rejects.toBeInstanceOf(ErrorHuella)
  })

  it('sin huella en el dispositivo solo ofrece TOTP', async () => {
    vi.spyOn(huellaSimulada, 'disponible').mockResolvedValue(false)
    iniciarSesionDePrueba(REF)
    renderizarRuta('/seguridad')
    expect(await screen.findByText(/no tiene huella disponible/)).toBeInTheDocument()
  })

  it('cerrar sesión lleva al login', async () => {
    iniciarSesionDePrueba(REF)
    const { router } = renderizarRuta('/seguridad')
    await userEvent.click(await screen.findByRole('button', { name: 'Cerrar sesión' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
    expect(sesion.token()).toBeNull()
  })
})

describe('Seguridad: versión de la app', () => {
  it('muestra la versión instalada (fuera del APK de la CD dice "desarrollo")', async () => {
    iniciarSesionDePrueba(REF)
    renderizarRuta('/seguridad')
    expect(await screen.findByText('Versión de la app: desarrollo')).toBeInTheDocument()
  })
})
