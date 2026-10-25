import { describe, expect, it } from 'vitest'
import set from '../pruebas/datos/pii_rnf02_backend.json'
import { enmascarar } from './enmascarado'

// RNF-02 con la capa 1 SOLA (sin la capa 2 del servidor): el mismo set de 200 mensajes y 391 datos
// personales que usa el backend (tests/rnf/test_rnf02_pii.py) y su mismo detector de filtraciones.

const sinSeparadores = (t: string) => t.replace(/(?<=\d)[ .-](?=\d)/g, '')

function filtrados(datos: [string, string][], texto: string): string[] {
  const plano = sinSeparadores(texto)
  return datos
    .filter(([, valor]) => {
      const compacto = sinSeparadores(valor).replace(/^\+/, '')
      return texto.toLowerCase().includes(valor.toLowerCase()) || plano.includes(compacto)
    })
    .map(([tipo, valor]) => `${tipo} ${valor}`)
}

const mensajes = set.mensajes as { texto: string; datos: [string, string][] }[]

describe('RNF-02, capa 1 de la app con el set del backend', () => {
  it('control: sin enmascarar, el detector encuentra los 391 datos', () => {
    const total = mensajes.flatMap((m) => filtrados(m.datos, m.texto)).length
    expect({ mensajes: mensajes.length, datos: total }).toEqual({ mensajes: 200, datos: 391 })
  })

  it('con la capa 1: 0 de 391 datos personales en el texto que sale del celular', () => {
    const fugas = mensajes.flatMap((m) => filtrados(m.datos, enmascarar(m.texto).contenido))
    expect(fugas).toEqual([])
  })
})
