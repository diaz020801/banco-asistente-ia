import { useCallback, useSyncExternalStore } from 'react'

// "Ocultar saldos" es una preferencia de este celular (no un dato del banco): se recuerda en
// localStorage. Si el almacenamiento no está disponible, solo dura mientras la app esté abierta.
const CLAVE = 'banco.saldos-ocultos'
let enMemoria = false
const suscriptores = new Set<() => void>()

function leer(): boolean {
  try {
    return localStorage.getItem(CLAVE) === '1'
  } catch {
    return enMemoria
  }
}

function escribir(valor: boolean) {
  enMemoria = valor
  try {
    localStorage.setItem(CLAVE, valor ? '1' : '0')
  } catch {
    // Sin almacenamiento: queda en memoria.
  }
  suscriptores.forEach((s) => s())
}

const suscribir = (s: () => void) => {
  suscriptores.add(s)
  return () => suscriptores.delete(s)
}

export function useSaldosOcultos(): [boolean, () => void] {
  const ocultos = useSyncExternalStore(suscribir, leer)
  const alternar = useCallback(() => escribir(!leer()), [])
  return [ocultos, alternar]
}
