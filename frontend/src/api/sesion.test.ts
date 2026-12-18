import { describe, expect, it, vi } from 'vitest'
import { sesion } from './sesion'

const TOKEN = {
  access_token: 'jwt',
  token_type: 'bearer' as const,
  expira_en_s: 900,
  inactividad_max_s: 300,
}

describe('sesion', () => {
  it('guarda el token solo en memoria', () => {
    sesion.iniciar(TOKEN)
    expect(sesion.token()).toBe('jwt')
    expect(sesion.datos()).toEqual(TOKEN)
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
  })

  it('al cerrar avisa a los oyentes con el motivo', () => {
    const oyente = vi.fn()
    const quitar = sesion.alCerrar(oyente)
    sesion.iniciar(TOKEN)
    sesion.cerrar('inactividad')
    expect(sesion.token()).toBeNull()
    expect(oyente).toHaveBeenCalledWith('inactividad')
    quitar()
  })

  it('cerrar sin sesión no avisa dos veces', () => {
    const oyente = vi.fn()
    const quitar = sesion.alCerrar(oyente)
    sesion.cerrar('salida')
    expect(oyente).not.toHaveBeenCalled()
    quitar()
  })

  it('un oyente quitado ya no recibe avisos', () => {
    const oyente = vi.fn()
    sesion.alCerrar(oyente)()
    sesion.iniciar(TOKEN)
    sesion.cerrar('salida')
    expect(oyente).not.toHaveBeenCalled()
  })
})
