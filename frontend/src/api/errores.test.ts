import { describe, expect, it } from 'vitest'
import { ErrorApi, mensajeParaCliente, SIN_CONEXION } from './errores'

describe('ErrorApi', () => {
  it('usa el detail del backend como mensaje', () => {
    const error = new ErrorApi(400, 'Saldo insuficiente', 'abc123')
    expect(error.message).toBe('Saldo insuficiente')
    expect(error.traceId).toBe('abc123')
  })

  it('junta los mensajes de un 422 de Pydantic', () => {
    const error = new ErrorApi(422, [{ loc: ['body', 'monto'], msg: 'debe ser mayor que 0' }, {}])
    expect(error.message).toBe('debe ser mayor que 0')
  })

  it('sin detalle usa el código', () => {
    expect(new ErrorApi(500, null).message).toBe('Error 500')
    expect(new ErrorApi(422, [{}]).message).toBe('Error 422')
  })
})

describe('mensajeParaCliente', () => {
  it.each([400, 403, 409])('%i muestra el detail del backend', (status) => {
    expect(mensajeParaCliente(new ErrorApi(status, 'La acción venció'))).toBe('La acción venció')
  })

  it.each([
    [SIN_CONEXION, 'No se pudo conectar'],
    [401, 'Tu sesión terminó'],
    [404, 'No encontramos'],
    [422, 'Revisa los datos'],
    [429, 'Demasiados intentos'],
    [503, 'El asistente no está disponible'],
    [500, 'Ocurrió un error inesperado'],
  ])('%i usa un mensaje genérico', (status, esperado) => {
    expect(mensajeParaCliente(new ErrorApi(status, 'detalle interno'))).toContain(esperado)
  })

  it('400 sin detail usa el genérico', () => {
    expect(mensajeParaCliente(new ErrorApi(400, null))).toContain('error inesperado')
  })

  it('un error que no es de la API', () => {
    expect(mensajeParaCliente(new Error('x'))).toBe('Ocurrió un error inesperado.')
  })
})
