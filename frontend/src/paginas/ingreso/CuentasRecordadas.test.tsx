import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { sesion } from '../../api/sesion'
import type { LoginCrear } from '../../api/tipos'
import { almacenDesarrollo, crearCuentas } from '../../lib/cuentasRecordadas'
import { referenciaCliente } from '../../lib/huella'
import { api, LOGIN } from '../../pruebas/mocks/manejadores'
import { servidor } from '../../pruebas/mocks/servidor'
import { renderizarRuta } from '../../pruebas/utilidades'

const cuentas = crearCuentas(almacenDesarrollo)

async function marcarClave(clave = '123456') {
  const grilla = (await screen.findByRole('button', { name: '7' })).parentElement!
  for (const d of clave) await userEvent.click(within(grilla).getByRole('button', { name: d }))
}

async function pasarSegundoFactor() {
  await screen.findByText('Segundo factor')
  await userEvent.click(screen.getByLabelText('Dígito 1 de 6'))
  await userEvent.keyboard('849201')
}

function capturarLogins() {
  const cuerpos: LoginCrear[] = []
  servidor.use(
    http.post(api('/auth/login'), async ({ request }) => {
      cuerpos.push((await request.json()) as LoginCrear)
      return HttpResponse.json(LOGIN)
    }),
  )
  return cuerpos
}

async function recordarAna() {
  await cuentas.recordar({
    id: await referenciaCliente('DNI', '70123456'),
    tipo_documento: 'DNI',
    documento: '70123456',
    numero_tarjeta: '4557895555123456',
    nombre: 'Ana',
  })
}

async function ingresoCompleto({ recordar }: { recordar: boolean }) {
  await userEvent.type(await screen.findByLabelText('Número de documento'), '45678912')
  await userEvent.type(screen.getByLabelText('N.° de tarjeta de débito'), '4557891234567890')
  if (recordar)
    await userEvent.click(screen.getByRole('switch', { name: 'Recordar en este celular' }))
  await marcarClave()
  await userEvent.click(screen.getByRole('button', { name: /Iniciar sesión/ }))
  await pasarSegundoFactor()
  await screen.findByRole('heading', { name: /^Hola/ })
}

describe('recordar la cuenta en este celular (como el BCP)', () => {
  it('el interruptor viene desactivado y sin activarlo no se guarda nada', async () => {
    renderizarRuta('/login')
    const interruptor = await screen.findByRole('switch', { name: 'Recordar en este celular' })
    expect(interruptor).not.toBeChecked()
    expect(interruptor).toHaveAttribute('aria-checked', 'false')
    await ingresoCompleto({ recordar: false })
    expect((await cuentas.leer()).cuentas).toEqual([])
  })

  it('activado: tras el segundo factor guarda la cuenta con el nombre que da el banco', async () => {
    renderizarRuta('/login')
    await ingresoCompleto({ recordar: true })
    await waitFor(async () => expect((await cuentas.leer()).cuentas).toHaveLength(1))
    const [cuenta] = (await cuentas.leer()).cuentas
    expect(cuenta).toMatchObject({
      tipo_documento: 'DNI',
      documento: '45678912',
      numero_tarjeta: '4557891234567890',
      nombre: 'Carlos',
    })
  })

  it('si el segundo factor falla no se recuerda nada', async () => {
    servidor.use(
      http.post(api('/auth/mfa/totp'), () =>
        HttpResponse.json({ detail: 'Código incorrecto' }, { status: 401 }),
      ),
    )
    renderizarRuta('/login')
    await userEvent.type(await screen.findByLabelText('Número de documento'), '45678912')
    await userEvent.type(screen.getByLabelText('N.° de tarjeta de débito'), '4557891234567890')
    await userEvent.click(screen.getByRole('switch', { name: 'Recordar en este celular' }))
    await marcarClave()
    await userEvent.click(screen.getByRole('button', { name: /Iniciar sesión/ }))
    await pasarSegundoFactor()
    await screen.findByRole('alert')
    expect((await cuentas.leer()).cuentas).toEqual([])
  })

  it('con una cuenta recordada solo pide la clave, pero envía documento y tarjeta completos', async () => {
    await recordarAna()
    const cuerpos = capturarLogins()
    renderizarRuta('/login')
    expect(await screen.findByText('Ana')).toBeInTheDocument()
    expect(screen.getByText('DNI · Tarjeta •••• 3456')).toBeInTheDocument()
    expect(screen.queryByLabelText('Número de documento')).not.toBeInTheDocument()
    expect(screen.queryByText(/4557895555123456|70123456/)).not.toBeInTheDocument()
    await marcarClave()
    await userEvent.click(screen.getByRole('button', { name: /Iniciar sesión/ }))
    await pasarSegundoFactor()
    await screen.findByRole('heading', { name: /^Hola/ })
    expect(cuerpos[0]).toMatchObject({
      tipo_documento: 'DNI',
      documento: '70123456',
      numero_tarjeta: '4557895555123456',
    })
    expect(sesion.referencia()).toBe(await referenciaCliente('DNI', '70123456'))
  })

  it('una clave mal marcada con la cuenta recordada pide marcarla otra vez', async () => {
    await recordarAna()
    renderizarRuta('/login')
    await screen.findByText('Ana')
    await marcarClave('12')
    await userEvent.click(screen.getByRole('button', { name: /Iniciar sesión/ }))
    expect(screen.getByText('Ingresa tu clave de 6 dígitos')).toBeInTheDocument()
  })

  it('Cambiar: elegir otra cuenta guardada, agregar una nueva y volver', async () => {
    await recordarAna()
    await cuentas.recordar({
      id: 'ref-luis',
      tipo_documento: 'CE',
      documento: '001234567',
      numero_tarjeta: '4557897777987650',
      nombre: 'Luis',
    })
    renderizarRuta('/login')
    expect(await screen.findByText('Luis')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Cambiar' }))
    const hoja = screen.getByRole('dialog', { name: 'Cuentas guardadas' })
    expect(within(hoja).getByRole('button', { name: /^Luis/ })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    await userEvent.click(within(hoja).getByRole('button', { name: /^Ana/ }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByText('DNI · Tarjeta •••• 3456')).toBeInTheDocument()
    expect((await cuentas.leer()).seleccionada).toBe(await referenciaCliente('DNI', '70123456'))

    await userEvent.click(screen.getByRole('button', { name: 'Cambiar' }))
    await userEvent.click(screen.getByRole('button', { name: 'Agregar otra tarjeta' }))
    expect(await screen.findByLabelText('Número de documento')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Usar una cuenta guardada' }))
    expect(await screen.findByText('Ana')).toBeInTheDocument()
  })

  it('Quitar una cuenta; sin cuentas vuelve el formulario completo', async () => {
    await recordarAna()
    renderizarRuta('/login')
    await screen.findByText('Ana')
    await userEvent.click(screen.getByRole('button', { name: 'Cambiar' }))
    await userEvent.click(
      screen.getByRole('button', { name: 'Quitar la cuenta de Ana de este celular' }),
    )
    expect(await screen.findByLabelText('Número de documento')).toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: 'Usar una cuenta guardada' }),
    ).not.toBeInTheDocument()
    expect((await cuentas.leer()).cuentas).toEqual([])
  })

  it('una cuenta sin nombre se muestra como "Cliente"', async () => {
    await cuentas.recordar({
      id: 'r',
      tipo_documento: 'RUC',
      documento: '20123456789',
      numero_tarjeta: '4557891234567890',
      nombre: '',
    })
    renderizarRuta('/login')
    expect(await screen.findByText('Cliente')).toBeInTheDocument()
    expect(screen.getByText('RUC · Tarjeta •••• 7890')).toBeInTheDocument()
  })
})
