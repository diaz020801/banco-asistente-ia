// Cuentas recordadas en este celular ("Recordar en este celular", como la app del BCP): para no
// escribir el documento y la tarjeta en cada ingreso. El login sigue enviando los tres datos al
// backend (especificación, línea 91) y sigue pidiendo la clave con teclado aleatorio + segundo factor
// (RNF-03): recordar no salta ningún factor.
//
// El número completo de tarjeta tiene que guardarse (el backend lo pide para el login), así que:
// - en el APK va CIFRADO con una clave del Keystore de Android (@capgo/capacitor-native-biometric,
//   setData sin control biométrico: se lee sin huella, como la pantalla de login lo necesita);
// - en el navegador solo en desarrollo (localStorage); en un build web no se ofrece.
// En pantalla solo se muestran el nombre y los últimos 4 dígitos. La regla "nunca guardar el número
// completo de una tarjeta" de CLAUDE.md es de la base de datos del backend y sigue intacta.

import { Capacitor } from '@capacitor/core'
import { NativeBiometric } from '@capgo/capacitor-native-biometric'
import type { TipoDocumento } from '../api/tipos'

export interface CuentaRecordada {
  // El mismo resumen del documento que identifica al cliente para la huella (referenciaCliente).
  id: string
  tipo_documento: TipoDocumento
  documento: string
  numero_tarjeta: string
  nombre: string
}

interface Guardado {
  cuentas: CuentaRecordada[]
  seleccionada: string | null
}

export interface AlmacenCuentas {
  leer(): Promise<string | null>
  escribir(valor: string): Promise<void>
}

const CLAVE = 'cuentas-recordadas'

// Clave de TanStack Query para la lista (se vacía al cerrar sesión con el resto de la caché).
export const claveCuentasRecordadas = ['cuentas-recordadas'] as const

export const almacenNativo: AlmacenCuentas = {
  async leer() {
    try {
      return (await NativeBiometric.getData({ key: CLAVE })).value
    } catch {
      return null // "No data found": aún no hay cuentas recordadas
    }
  },
  async escribir(valor) {
    await NativeBiometric.setData({ key: CLAVE, value: valor })
  },
}

export const almacenDesarrollo: AlmacenCuentas = {
  async leer() {
    try {
      return localStorage.getItem(`banco.dev.${CLAVE}`)
    } catch {
      return null
    }
  },
  async escribir(valor) {
    localStorage.setItem(`banco.dev.${CLAVE}`, valor)
  },
}

export function obtenerAlmacen(
  esNativa = Capacitor.isNativePlatform(),
  esDev = import.meta.env.DEV,
): AlmacenCuentas | null {
  if (esNativa) return almacenNativo
  return esDev ? almacenDesarrollo : null
}

const VACIO: Guardado = { cuentas: [], seleccionada: null }

async function leerGuardado(almacen: AlmacenCuentas): Promise<Guardado> {
  const texto = await almacen.leer()
  if (!texto) return VACIO
  try {
    const datos = JSON.parse(texto) as Partial<Guardado>
    return { cuentas: datos.cuentas ?? [], seleccionada: datos.seleccionada ?? null }
  } catch {
    return VACIO
  }
}

export const ultimos4 = (tarjeta: string) => tarjeta.slice(-4)

export function crearCuentas(almacen: AlmacenCuentas) {
  const escribir = (g: Guardado) => almacen.escribir(JSON.stringify(g))
  return {
    leer: () => leerGuardado(almacen),

    // Tras un ingreso completo (segundo factor incluido): agrega o actualiza y la deja elegida.
    async recordar(cuenta: CuentaRecordada): Promise<void> {
      const g = await leerGuardado(almacen)
      const otras = g.cuentas.filter((c) => c.id !== cuenta.id)
      await escribir({ cuentas: [...otras, cuenta], seleccionada: cuenta.id })
    },

    async elegir(id: string): Promise<void> {
      const g = await leerGuardado(almacen)
      if (g.cuentas.some((c) => c.id === id)) await escribir({ ...g, seleccionada: id })
    },

    async olvidar(id: string): Promise<void> {
      const g = await leerGuardado(almacen)
      const cuentas = g.cuentas.filter((c) => c.id !== id)
      const seleccionada = g.seleccionada === id ? (cuentas[0]?.id ?? null) : g.seleccionada
      await escribir({ cuentas, seleccionada })
    },
  }
}

export type Cuentas = ReturnType<typeof crearCuentas>

const almacen = obtenerAlmacen()
// null en un build web: ahí no se ofrece "Recordar en este celular".
export const cuentasRecordadas: Cuentas | null = almacen ? crearCuentas(almacen) : null
