import { describe, expect, it } from 'vitest'
import { enmascarar, MAX_ENTIDADES, pasaLuhn, prepararMensaje } from './enmascarado'

// Formatos que valida el backend en MensajeCrear (backend/app/schemas/chat.py).
const MARCADOR_SENSIBLE = /^\[(CCI|CUENTA|TARJETA)_\d{1,2}\]$/
const FORMATOS: Record<string, RegExp> = {
  CCI: /^\d{20}$/,
  CUENTA: /^\d{3}-\d{8}-\d-\d{2}$/,
  TARJETA: /^\d{13,19}$/,
}

function problemasDeEntidad(marcador: string, valor: string, contenido: string): string[] {
  const tipo = marcador.slice(1).split('_')[0] ?? ''
  const reglas: [boolean, string][] = [
    [MARCADOR_SENSIBLE.test(marcador), 'marcador no permitido'],
    [contenido.includes(marcador), 'no está en el texto'],
    [FORMATOS[tipo]?.test(valor) ?? false, 'formato inválido'],
    [tipo !== 'TARJETA' || pasaLuhn(valor), 'no pasa Luhn'],
    [valor.length <= 30, 'más de 30 caracteres'],
  ]
  return reglas.filter(([cumple]) => !cumple).map(([, problema]) => `${marcador}: ${problema}`)
}

// Lista lo que el backend rechazaría con 422; vacía = cumple el contrato.
function incumplimientos({ contenido, entidades }: ReturnType<typeof enmascarar>): string[] {
  const pares = Object.entries(entidades)
  return [
    ...(pares.length > 5 ? [`${pares.length} entidades (máximo 5)`] : []),
    ...(contenido.length > 1000 ? ['contenido de más de 1000 caracteres'] : []),
    ...pares.flatMap(([marcador, valor]) => problemasDeEntidad(marcador, valor, contenido)),
  ]
}

describe('pasaLuhn', () => {
  it.each([
    ['4557891234567890', true],
    ['4557891234567893', false],
    ['4111111111111111', true],
    ['4111111111111112', false],
    ['79927398713', true],
  ])('%s → %s', (n, ok) => expect(pasaLuhn(n)).toBe(ok))
})

describe('enmascarar: datos que el backend necesita (van en entidades)', () => {
  it('CCI: marcador en el texto y el valor aparte (ejemplo de la guía)', () => {
    const r = enmascarar('transfiere 50 soles al 00219311223344012012')
    expect(r).toEqual({
      contenido: 'transfiere 50 soles al [CCI_1]',
      entidades: { '[CCI_1]': '00219311223344012012' },
      protegidos: [{ marcador: '[CCI_1]', tipo: 'CCI' }],
    })
    expect(incumplimientos(r)).toEqual([])
  })

  it('CCI con espacios o guiones: el valor se normaliza a 20 dígitos', () => {
    const r = enmascarar('al CCI 002-193-112233440120-12, porfa')
    expect(r.contenido).toBe('al CCI [CCI_1], porfa')
    expect(r.entidades['[CCI_1]']).toBe('00219311223344012012')
  })

  it('cuenta con su formato 3-8-1-2', () => {
    const r = enmascarar('a la cuenta 193-11223344-0-12.')
    expect(r.contenido).toBe('a la cuenta [CUENTA_1].')
    expect(r.entidades).toEqual({ '[CUENTA_1]': '193-11223344-0-12' })
  })

  it('tarjeta que pasa Luhn, con espacios', () => {
    const r = enmascarar('bloquea mi tarjeta 4557 8912 3456 7890 por favor')
    expect(r.contenido).toBe('bloquea mi tarjeta [TARJETA_1] por favor')
    expect(r.entidades).toEqual({ '[TARJETA_1]': '4557891234567890' })
    expect(incumplimientos(r)).toEqual([])
  })

  it('número largo que NO pasa Luhn: se oculta como NUMERO y no se envía', () => {
    const r = enmascarar('mi tarjeta es 4557-8912-3456-7893')
    expect(r.contenido).toBe('mi tarjeta es [NUMERO_1]')
    expect(r.entidades).toEqual({})
  })
})

describe('enmascarar: datos que no hacen falta (marcador sin valor)', () => {
  it.each([
    ['mi DNI es 45678912', 'mi DNI es [DNI_1]', 'DNI'],
    ['DNI 45.678.912', 'DNI [DNI_1]', 'DNI'],
    ['DNI 45 678 912', 'DNI [DNI_1]', 'DNI'],
    ['mi DNI es 45.678.912.', 'mi DNI es [DNI_1].', 'DNI'],
    ['CE 001234567', 'CE [DOCUMENTO_1]', 'DOCUMENTO'],
    ['RUC 20123456789', 'RUC [DOCUMENTO_1]', 'DOCUMENTO'],
    ['escríbeme a carlos.quispe@example.com', 'escríbeme a [CORREO_1]', 'CORREO'],
    ['correo josé.peña@correo.pe', 'correo [CORREO_1]', 'CORREO'],
    ['llámame al 987654321', 'llámame al [TELEFONO_1]', 'TELEFONO'],
    ['o al +51 987 654 321', 'o al [TELEFONO_1]', 'TELEFONO'],
    ['al 987-654-321', 'al [TELEFONO_1]', 'TELEFONO'],
  ])('%s', (texto, esperado, tipo) => {
    const r = enmascarar(texto)
    expect(r.contenido).toBe(esperado)
    expect(r.entidades).toEqual({})
    expect(r.protegidos[0]?.tipo).toBe(tipo)
  })
})

describe('enmascarar: lo que NO es dato personal queda igual', () => {
  it.each([
    '¿cuánto tengo en mi cuenta?',
    'transfiere 1500 soles',
    'quiero bloquear mi tarjeta terminada en 7890',
    '¿qué tasa paga el plazo fijo a 360 días?',
    'el 24/10/2026 a las 14:20',
    'S/ 4,850.75',
    'lo que pasó el 2026-10-24',
  ])('%s', (texto) => {
    const r = enmascarar(texto)
    expect(r.contenido).toBe(texto)
    expect(r.protegidos).toEqual([])
  })
})

describe('enmascarar: casos combinados', () => {
  it('varios datos, cada uno con su marcador y numeración por tipo', () => {
    const r = enmascarar(
      'Soy 45678912, pasa 100 del 193-45678912-0-35 al 00219311223344012012 y al 00219398765432100007',
    )
    expect(r.contenido).toBe('Soy [DNI_1], pasa 100 del [CUENTA_1] al [CCI_1] y al [CCI_2]')
    expect(Object.keys(r.entidades)).toEqual(['[CUENTA_1]', '[CCI_1]', '[CCI_2]'])
    expect(incumplimientos(r)).toEqual([])
  })

  it('el mismo valor repetido usa el mismo marcador', () => {
    const r = enmascarar('00219311223344012012 o sea 00219311223344012012')
    expect(r.contenido).toBe('[CCI_1] o sea [CCI_1]')
    expect(r.protegidos).toHaveLength(1)
  })

  it('pegado a letras o signos', () => {
    const r = enmascarar('CCI:00219311223344012012.DNI:45678912')
    expect(r.contenido).toBe('CCI:[CCI_1].DNI:[DNI_1]')
  })

  it('respeta los marcadores que ya traía el texto y sigue la numeración', () => {
    const r = enmascarar('del [CCI_1] al 00219398765432100007')
    expect(r.contenido).toBe('del [CCI_1] al [CCI_2]')
    expect(r.entidades).toEqual({ '[CCI_2]': '00219398765432100007' })
  })

  it(`más de ${MAX_ENTIDADES} datos sensibles: todos se ocultan, solo ${MAX_ENTIDADES} van en entidades`, () => {
    const ccis = Array.from({ length: 7 }, (_, i) => `0021931122334401201${i}`)
    const r = enmascarar(ccis.join(' y '))
    expect(r.contenido).toBe(Array.from({ length: 7 }, (_, i) => `[CCI_${i + 1}]`).join(' y '))
    expect(Object.keys(r.entidades)).toHaveLength(MAX_ENTIDADES)
    expect(incumplimientos(r)).toEqual([])
  })

  it('texto vacío', () => {
    expect(enmascarar('')).toEqual({ contenido: '', entidades: {}, protegidos: [] })
  })
})

// ---------------------------------------------------------------- corpus (RNF-02)
// Mensajes generados de forma determinista con datos personales en formatos distintos. Ningún
// dato debe quedar visible en `contenido` (lo único que el backend podría pasar al modelo).

function generador(semilla: number) {
  let x = semilla
  return () => {
    x = (x * 1103515245 + 12345) % 2 ** 31
    return x / 2 ** 31
  }
}

function conLuhn(prefijo: string): string {
  for (let d = 0; d <= 9; d++) if (pasaLuhn(prefijo + d)) return prefijo + d
  throw new Error('imposible')
}

function corpus(cantidad: number) {
  const azar = generador(20261024)
  const digitos = (n: number) => Array.from({ length: n }, () => Math.floor(azar() * 10)).join('')
  const separar = (s: string, sep: string, cada: number) =>
    s.replace(new RegExp(`(\\d{${cada}})(?=\\d)`, 'g'), `$1${sep}`)
  const fabricas: (() => string)[] = [
    () => `002${digitos(17)}`,
    () => separar(`002${digitos(17)}`, ' ', 4),
    () => `${digitos(3)}-${digitos(8)}-${digitos(1)}-${digitos(2)}`,
    () => conLuhn(`4557${digitos(11)}`),
    () => separar(conLuhn(`4557${digitos(11)}`), '-', 4),
    () => `4${digitos(7)}`,
    () => `0${digitos(8)}`,
    () => `20${digitos(9)}`,
    () => `9${digitos(8)}`,
    () => `+51 9${digitos(2)} ${digitos(3)} ${digitos(3)}`,
    () => `cliente${digitos(4)}@correo.pe`,
    // Los mismos formatos del set de RNF-02 del backend (tests/rnf/test_rnf02_pii.py).
    () => `${digitos(2)}.${digitos(3)}.${digitos(3)}`,
    () => `${digitos(2)} ${digitos(3)} ${digitos(3)}`,
    () => `${digitos(3)}.${digitos(3)}.${digitos(8)}.${digitos(3)}.${digitos(3)}`,
    () => separar(conLuhn(`4${digitos(14)}`), '.', 4),
    () => `51${'9'}${digitos(2)}.${digitos(3)}.${digitos(3)}`,
    () => `ana.maria${digitos(3)}@unamad.edu.pe`,
  ]
  const plantillas = [
    (d: string) => `transfiere 50 soles a ${d} por favor`,
    (d: string) => `${d}`,
    (d: string) => `mi dato es ${d}.`,
    (d: string) => `¿puedes revisar ${d}?`,
    (d: string) => `dato:${d},gracias`,
  ]
  return Array.from({ length: cantidad }, () => {
    const dato = fabricas[Math.floor(azar() * fabricas.length)]!()
    const plantilla = plantillas[Math.floor(azar() * plantillas.length)]!
    return { dato, mensaje: plantilla(dato) }
  })
}

describe('corpus de 1 000 mensajes con datos personales (RNF-02, capa 1)', () => {
  const casos = corpus(1000)

  it('0 datos personales quedan en el texto que se envía', () => {
    const filtrados = casos.filter(({ dato, mensaje }) => {
      const { contenido } = enmascarar(mensaje)
      const digitosDelDato = dato.replace(/\D/g, '')
      return (
        contenido.includes(dato) ||
        (digitosDelDato.length >= 8 && contenido.replace(/\D/g, '').includes(digitosDelDato))
      )
    })
    expect(filtrados).toEqual([])
  })

  it('todo lo que va en entidades cumple el contrato del backend', () => {
    const errores = casos.flatMap(({ mensaje }) => incumplimientos(enmascarar(mensaje)))
    expect(errores).toEqual([])
  })
})

describe('prepararMensaje', () => {
  it('sin datos sensibles no manda entidades', () => {
    expect(prepararMensaje('  ¿cuál es mi saldo?  ')).toEqual({
      cuerpo: { contenido: '¿cuál es mi saldo?' },
      protegidos: [],
    })
  })

  it('con CCI manda el marcador y la entidad; el DNI solo como marcador', () => {
    const { cuerpo, protegidos } = prepararMensaje('soy 45678912, envía 20 al 00219311223344012012')
    expect(cuerpo).toEqual({
      contenido: 'soy [DNI_1], envía 20 al [CCI_1]',
      entidades: { '[CCI_1]': '00219311223344012012' },
    })
    expect(protegidos.map((p) => p.tipo)).toEqual(['DNI', 'CCI'])
  })
})
