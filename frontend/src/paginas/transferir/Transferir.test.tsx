import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import { dispositivos, huellaSimulada } from '../../lib/huella'
import { api, CCI_ANA, DESAFIO, DISPOSITIVO, TRANSFERENCIA } from '../../pruebas/mocks/manejadores'
import { servidor } from '../../pruebas/mocks/servidor'
import { iniciarSesionDePrueba, renderizarRuta } from '../../pruebas/utilidades'

const REF = 'ref-cliente'
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/

interface Pedido {
  cuerpo: Record<string, unknown>
  clave: string | null
}

function capturarTransferencias(respuestas: (() => Response)[] = []) {
  const pedidos: Pedido[] = []
  servidor.use(
    http.post(api('/transferencias'), async ({ request }) => {
      pedidos.push({
        cuerpo: (await request.json()) as Record<string, unknown>,
        clave: request.headers.get('X-Idempotency-Key'),
      })
      const respuesta = respuestas[pedidos.length - 1]
      return respuesta ? respuesta() : HttpResponse.json(TRANSFERENCIA, { status: 201 })
    }),
  )
  return pedidos
}

async function abrir(ruta = '/transferir?origen=c-pen') {
  iniciarSesionDePrueba(REF)
  const resultado = renderizarRuta(ruta)
  await screen.findByLabelText(/Cuenta Simple Soles/)
  return resultado
}

async function llenar({ cci = CCI_ANA, monto = '10' } = {}) {
  await userEvent.type(screen.getByLabelText('CCI de destino'), cci)
  await userEvent.type(screen.getByLabelText('Monto'), monto)
}

const continuar = () => userEvent.click(screen.getByRole('button', { name: 'Continuar' }))

async function confirmarConTotp(codigo = '849201') {
  await userEvent.click(screen.getByLabelText('Dígito 1 de 6'))
  await userEvent.keyboard(codigo)
  await userEvent.click(screen.getByRole('button', { name: 'Confirmar transferencia' }))
}

describe('formulario de transferencia', () => {
  it('llega con la cuenta de origen elegida y muestra el titular del CCI', async () => {
    await abrir()
    expect(screen.getByLabelText(/Cuenta Simple Soles/)).toBeChecked()
    await userEvent.type(screen.getByLabelText('CCI de destino'), CCI_ANA)
    expect(await screen.findByText('Ana M*** R***')).toBeInTheDocument()
  })

  it('valida todo antes de pedir el segundo factor', async () => {
    await abrir('/transferir')
    await continuar()
    expect(screen.getByText('Elige la cuenta de origen')).toBeInTheDocument()
    expect(screen.getByText('El CCI tiene 20 dígitos')).toBeInTheDocument()
    expect(screen.getByText('Escribe un monto válido, por ejemplo 150.50')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('no deja enviar más que el saldo, cero ni a la misma cuenta', async () => {
    await abrir()
    await llenar({ cci: '00219345678912000035', monto: '4850.76' })
    await continuar()
    expect(screen.getByText('No tienes saldo suficiente')).toBeInTheDocument()
    expect(screen.getByText('Es la misma cuenta de origen')).toBeInTheDocument()
    await userEvent.clear(screen.getByLabelText('Monto'))
    await userEvent.type(screen.getByLabelText('Monto'), '0')
    await continuar()
    expect(screen.getByText('El monto debe ser mayor que cero')).toBeInTheDocument()
  })

  it('un CCI que no existe no deja continuar', async () => {
    await abrir()
    await llenar({ cci: '00219399999999999999' })
    expect(await screen.findByText('No encontramos una cuenta con ese CCI')).toBeInTheDocument()
    await continuar()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('si falla la consulta del titular lo avisa', async () => {
    servidor.use(http.get(api('/transferencias/titular'), () => HttpResponse.error()))
    await abrir()
    await userEvent.type(screen.getByLabelText('CCI de destino'), CCI_ANA)
    expect(await screen.findByText(/No se pudo consultar el titular/)).toBeInTheDocument()
  })

  it('el número de cuenta se formatea mientras se escribe', async () => {
    await abrir()
    await userEvent.click(screen.getByText('N.° de cuenta'))
    const campo = screen.getByLabelText('Número de cuenta de destino')
    await userEvent.type(campo, '19311223344012x99')
    expect(campo).toHaveValue('193-11223344-0-12')
  })

  it('acepta coma decimal y descarta letras en el monto', async () => {
    await abrir()
    const monto = screen.getByLabelText('Monto')
    await userEvent.type(monto, '12,5a0')
    expect(monto).toHaveValue('12.50')
  })

  it('si falla la posición se puede reintentar', async () => {
    servidor.use(http.get(api('/cuentas'), () => HttpResponse.error(), { once: true }))
    iniciarSesionDePrueba(REF)
    renderizarRuta('/transferir')
    await userEvent.click(await screen.findByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByLabelText(/Cuenta Simple Soles/)).toBeInTheDocument()
  })
})

describe('confirmación e idempotencia', () => {
  it('resume la operación con el saldo después del cargo', async () => {
    await abrir()
    await llenar({ monto: '850.75' })
    await continuar()
    const hoja = screen.getByRole('dialog', { name: 'Confirmar transferencia' })
    expect(within(hoja).getByText('S/ 850.75')).toBeInTheDocument()
    expect(within(hoja).getByText('S/ 4,000.00')).toBeInTheDocument()
    expect(within(hoja).getByText('002-193-112233440120-12')).toBeInTheDocument()
    expect(within(hoja).getByText('Ana M*** R***')).toBeInTheDocument()
  })

  it('con TOTP envía los datos, el monto normalizado y una clave de idempotencia UUID', async () => {
    const pedidos = capturarTransferencias()
    await abrir()
    await llenar({ monto: '10' })
    await continuar()
    await confirmarConTotp()
    expect(await screen.findByText('Transferencia realizada')).toBeInTheDocument()
    expect(pedidos).toHaveLength(1)
    expect(pedidos[0]!.cuerpo).toEqual({
      id_cuenta_origen: 'c-pen',
      cci_destino: CCI_ANA,
      monto: '10.00',
      moneda: 'PEN',
      step_up: { metodo: 'totp', codigo_totp: '849201' },
    })
    expect(pedidos[0]!.clave).toMatch(UUID)
    expect(screen.getByText('Ana M*** R***')).toBeInTheDocument()
    expect(screen.getByText('S/ 4,840.75')).toBeInTheDocument()
  })

  it('con huella, el desafío lleva exactamente los mismos datos de la transferencia', async () => {
    dispositivos.guardar(REF, DISPOSITIVO.id_dispositivo)
    await huellaSimulada.guardarClave(REF, DISPOSITIVO.clave_dispositivo_b64)
    let operacion: unknown
    servidor.use(
      http.post(api('/auth/biometria/desafio'), async ({ request }) => {
        operacion = ((await request.json()) as { operacion: unknown }).operacion
        return HttpResponse.json(DESAFIO)
      }),
    )
    const pedidos = capturarTransferencias()
    await abrir()
    await userEvent.click(screen.getByText('N.° de cuenta'))
    await userEvent.type(screen.getByLabelText('Número de cuenta de destino'), '19311223344012')
    await userEvent.type(screen.getByLabelText('Monto'), '25.5')
    await continuar()
    await userEvent.click(screen.getByRole('button', { name: 'Simular huella (desarrollo)' }))
    await screen.findByText('Transferencia realizada')
    expect(operacion).toEqual({
      tipo: 'transferencia',
      id_cuenta_origen: 'c-pen',
      cuenta_destino: '193-11223344-0-12',
      monto: '25.50',
      moneda: 'PEN',
    })
    const { step_up, ...datos } = pedidos[0]!.cuerpo
    expect({ tipo: 'transferencia', ...datos }).toEqual(operacion)
    expect(step_up).toMatchObject({ metodo: 'biometria', id_desafio: DESAFIO.id_desafio })
  })

  it('corte de red y reintento: misma clave, y el 409 se muestra como ya hecha', async () => {
    const pedidos = capturarTransferencias([
      () => HttpResponse.error(),
      () =>
        HttpResponse.json(
          { detail: 'Esta transferencia ya se procesó', id_transferencia: 'abc12345-0000' },
          { status: 409 },
        ),
    ])
    await abrir()
    await llenar()
    await continuar()
    await confirmarConTotp('111111')
    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo conectar')
    await confirmarConTotp('222222')
    expect(await screen.findByText('Esta transferencia ya se había realizado')).toBeInTheDocument()
    expect(screen.getByText('Operación abc12345')).toBeInTheDocument()
    expect(pedidos).toHaveLength(2)
    expect(pedidos[1]!.clave).toBe(pedidos[0]!.clave)
  })

  it('si el cliente cambia los datos, es otra transferencia: clave nueva', async () => {
    const pedidos = capturarTransferencias([
      () => HttpResponse.json({ detail: 'Código incorrecto' }, { status: 403 }),
    ])
    await abrir()
    await llenar({ monto: '10' })
    await continuar()
    await confirmarConTotp('000000')
    expect(await screen.findByRole('alert')).toHaveTextContent('Código incorrecto')
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar' }))
    await userEvent.type(screen.getByLabelText('Monto'), '0')
    await continuar()
    await confirmarConTotp()
    await screen.findByText('Transferencia realizada')
    expect(pedidos[1]!.cuerpo.monto).toBe('100.00')
    expect(pedidos[1]!.clave).not.toBe(pedidos[0]!.clave)
  })

  it('reabrir la confirmación con los mismos datos conserva la clave', async () => {
    const pedidos = capturarTransferencias([
      () => HttpResponse.json({ detail: 'Código incorrecto' }, { status: 403 }),
    ])
    await abrir()
    await llenar()
    await continuar()
    await confirmarConTotp('000000')
    await screen.findByRole('alert')
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar' }))
    await continuar()
    await confirmarConTotp()
    await screen.findByText('Transferencia realizada')
    expect(pedidos[1]!.clave).toBe(pedidos[0]!.clave)
  })

  it('error de negocio (400): muestra el detail', async () => {
    capturarTransferencias([
      () => HttpResponse.json({ detail: 'Saldo insuficiente' }, { status: 400 }),
    ])
    await abrir()
    await llenar()
    await continuar()
    await confirmarConTotp()
    expect(await screen.findByRole('alert')).toHaveTextContent('Saldo insuficiente')
  })

  it('al terminar refresca los saldos y vuelve al inicio', async () => {
    let consultasPosicion = 0
    servidor.use(
      http.get(api('/cuentas'), async () => {
        consultasPosicion++
        const { POSICION } = await import('../../pruebas/mocks/manejadores')
        return HttpResponse.json(POSICION)
      }),
    )
    const { router } = await abrir()
    await llenar()
    await continuar()
    await confirmarConTotp()
    await screen.findByText('Transferencia realizada')
    await waitFor(() => expect(consultasPosicion).toBe(2))
    await userEvent.click(screen.getByRole('link', { name: 'Volver al inicio' }))
    expect(router.state.location.pathname).toBe('/inicio')
  })
})

describe('transferencia desde un QR', () => {
  it('llega con el CCI, la cuenta de la misma moneda y el foco en el monto', async () => {
    iniciarSesionDePrueba(REF)
    renderizarRuta(`/transferir?cci=${CCI_ANA}&moneda=USD`)
    expect(await screen.findByText(/Pago con QR/)).toBeInTheDocument()
    expect(screen.getByLabelText(/Cuenta Simple Dólares/)).toBeChecked()
    expect(screen.getByLabelText('CCI de destino')).toHaveValue(CCI_ANA)
    expect(await screen.findByText('Ana M*** R***')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByLabelText('Monto')).toHaveFocus())
  })

  it('el cliente puede cambiar la cuenta de origen', async () => {
    iniciarSesionDePrueba(REF)
    renderizarRuta(`/transferir?cci=${CCI_ANA}&moneda=USD`)
    await userEvent.click(await screen.findByLabelText(/Cuenta Simple Soles/))
    expect(screen.getByLabelText(/Cuenta Simple Soles/)).toBeChecked()
  })

  it.each([
    ['CCI incompleto', '?cci=00219&moneda=PEN'],
    ['moneda inventada', `?cci=${CCI_ANA}&moneda=EUR`],
  ])('con datos inválidos en la URL (%s) es el formulario normal', async (_, consulta) => {
    await abrir(`/transferir${consulta}`)
    expect(screen.queryByText(/Pago con QR/)).not.toBeInTheDocument()
    expect(screen.getByLabelText('CCI de destino')).toHaveValue('')
  })
})
