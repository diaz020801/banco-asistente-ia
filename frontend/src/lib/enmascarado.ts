// Capa 1 del enmascarado (RNF-02, F-06): antes de enviar un mensaje al chat, la app reemplaza los
// datos personales por marcadores. Mismo algoritmo y nombres que la capa 2 del servidor
// (backend/app/services/ia/enmascarado.py), que vuelve a enmascarar por si algo se escapa.
//
// - CCI, cuenta y tarjeta → [CCI_n], [CUENTA_n], [TARJETA_n]; el valor real va aparte en
//   `entidades` (sobre TLS) porque el backend lo necesita para preparar la operación. Nunca va al
//   modelo ni al historial.
// - Correo, teléfono, DNI, otros documentos y números largos que no pasan Luhn → marcador SIN
//   enviar el valor: no hacen falta para operar.
//
// Criterio: ante la duda, se enmascara.

import type { MensajeCrear } from '../api/tipos'

export type TipoDato =
  'CORREO' | 'CUENTA' | 'CCI' | 'TARJETA' | 'TELEFONO' | 'DNI' | 'DOCUMENTO' | 'NUMERO'

export interface DatoProtegido {
  marcador: string
  tipo: TipoDato
}

export interface MensajeEnmascarado {
  contenido: string
  // marcador → valor real. Solo CCI, CUENTA y TARJETA, normalizados como los valida el backend.
  entidades: Record<string, string>
  // Para los chips de la conversación: qué se protegió (sin el valor).
  protegidos: DatoProtegido[]
}

// El servidor acepta como máximo 5 entidades (MensajeCrear). Las demás se enmascaran igual.
export const MAX_ENTIDADES = 5
const CON_VALOR: ReadonlySet<TipoDato> = new Set(['CCI', 'CUENTA', 'TARJETA'])

type TipoPatron = 'CORREO' | 'CUENTA' | 'CCI' | 'TARJETA' | 'TELEFONO' | 'DOCUMENTO' | 'DNI'

const PATRONES: [TipoPatron, RegExp][] = [
  ['CORREO', /[\p{L}\p{N}_.+-]+@[\p{L}\p{N}_-]+(?:\.[\p{L}\p{N}_-]+)+/gu],
  ['CUENTA', /(?<![\d-])\d{3}-\d{8}-\d-\d{2}(?![\d-])/g],
  ['CCI', /(?<!\d)(?:\d[ .-]?){19}\d(?!\d)/g],
  ['TARJETA', /(?<!\d)(?:\d[ .-]?){12,18}\d(?!\d)/g],
  ['TELEFONO', /(?<![\d+])(?:\+?51[ .-]?)?9\d{2}[ .-]?\d{3}[ .-]?\d{3}(?!\d)/g],
  ['DOCUMENTO', /(?<!\d)\d{8,12}(?!\d)/g],
  // Más que la capa 2 por regex: el DNI escrito en grupos ("45.678.912", "45 678 912"). En el
  // servidor lo detecta Presidio; aquí se oculta antes de salir del celular.
  ['DNI', /(?<!\d|\d\.)\d{2}([ .])\d{3}\1\d{3}(?!\d|\.\d)/g],
]

const PRIORIDAD: TipoDato[] = [
  'CORREO',
  'CUENTA',
  'CCI',
  'TARJETA',
  'TELEFONO',
  'DNI',
  'DOCUMENTO',
  'NUMERO',
]

const MARCADOR_EXISTENTE = /\[([A-Z]+)_(\d+)\]/g

interface Hallazgo {
  tipo: TipoDato
  inicio: number
  fin: number
}

export function pasaLuhn(digitos: string): boolean {
  let total = 0
  for (const [i, c] of [...digitos].reverse().entries()) {
    let d = Number(c)
    if (i % 2 === 1) d = d > 4 ? d * 2 - 9 : d * 2
    total += d
  }
  return total % 10 === 0
}

const soloDigitos = (texto: string) => texto.replace(/\D/g, '')

function tipoFinal(tipo: TipoPatron, valor: string): TipoDato {
  if (tipo === 'TARJETA' && !pasaLuhn(soloDigitos(valor))) return 'NUMERO'
  if (tipo === 'DOCUMENTO') return valor.length === 8 ? 'DNI' : 'DOCUMENTO'
  return tipo
}

function porPatrones(texto: string): Hallazgo[] {
  return PATRONES.flatMap(([tipo, patron]) =>
    [...texto.matchAll(patron)].map((m) => ({
      tipo: tipoFinal(tipo, m[0]),
      inicio: m.index,
      fin: m.index + m[0].length,
    })),
  )
}

// Lo que cae dentro de un marcador que el cliente ya escribió (p. ej. "[CCI_1]") no se toca.
function fueraDeMarcadores(texto: string, hallazgos: Hallazgo[]): Hallazgo[] {
  const ocupados = [...texto.matchAll(MARCADOR_EXISTENTE)].map((m) => [
    m.index,
    m.index + m[0].length,
  ])
  return hallazgos.filter((h) => !ocupados.some(([i = 0, f = 0]) => i <= h.inicio && h.inicio < f))
}

// El tramo más largo gana; a igual tramo, el tipo más específico.
function sinSolapamientos(hallazgos: Hallazgo[]): Hallazgo[] {
  const orden = [...hallazgos].sort(
    (a, b) =>
      b.fin - b.inicio - (a.fin - a.inicio) ||
      PRIORIDAD.indexOf(a.tipo) - PRIORIDAD.indexOf(b.tipo) ||
      a.inicio - b.inicio,
  )
  const elegidos: Hallazgo[] = []
  for (const h of orden) {
    if (elegidos.every((e) => h.fin <= e.inicio || h.inicio >= e.fin)) elegidos.push(h)
  }
  return elegidos.sort((a, b) => a.inicio - b.inicio)
}

// La numeración sigue después de los marcadores que ya traía el texto.
function contadoresIniciales(texto: string): Map<string, number> {
  const contadores = new Map<string, number>()
  for (const [, tipo = '', numero] of texto.matchAll(MARCADOR_EXISTENTE)) {
    contadores.set(tipo, Math.max(contadores.get(tipo) ?? 0, Number(numero)))
  }
  return contadores
}

// Como lo valida el backend: CCI y tarjeta solo dígitos; la cuenta con sus guiones.
function valorParaEntidad(tipo: TipoDato, valor: string): string {
  return tipo === 'CUENTA' ? valor : soloDigitos(valor)
}

export function enmascarar(texto: string): MensajeEnmascarado {
  const hallazgos = sinSolapamientos(fueraDeMarcadores(texto, porPatrones(texto)))
  const contadores = contadoresIniciales(texto)
  const porValor = new Map<string, string>()
  const entidades: Record<string, string> = {}
  const protegidos: DatoProtegido[] = []
  const partes: string[] = []
  let cursor = 0

  for (const h of hallazgos) {
    const valor = texto.slice(h.inicio, h.fin)
    let marcador = porValor.get(valor)
    if (!marcador) {
      const n = (contadores.get(h.tipo) ?? 0) + 1
      contadores.set(h.tipo, n)
      marcador = `[${h.tipo}_${n}]`
      porValor.set(valor, marcador)
      protegidos.push({ marcador, tipo: h.tipo })
      if (CON_VALOR.has(h.tipo) && Object.keys(entidades).length < MAX_ENTIDADES) {
        entidades[marcador] = valorParaEntidad(h.tipo, valor)
      }
    }
    partes.push(texto.slice(cursor, h.inicio), marcador)
    cursor = h.fin
  }
  partes.push(texto.slice(cursor))
  return { contenido: partes.join(''), entidades, protegidos }
}

// Cuerpo de POST /chat/conversaciones/{id}/mensajes: `entidades` solo si hay alguna.
export function prepararMensaje(texto: string): {
  cuerpo: MensajeCrear
  protegidos: DatoProtegido[]
} {
  const { contenido, entidades, protegidos } = enmascarar(texto.trim())
  const cuerpo: MensajeCrear = Object.keys(entidades).length
    ? { contenido, entidades }
    : { contenido }
  return { cuerpo, protegidos }
}
