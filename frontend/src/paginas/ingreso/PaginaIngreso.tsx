import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useState } from 'react'
import { Navigate, useLocation } from 'react-router'
import { claves, obtenerPosicion } from '../../api/banco'
import { sesion, type MotivoCierre } from '../../api/sesion'
import type { TokenSalida } from '../../api/tipos'
import { Chip } from '../../componentes/ui/Chip'
import { Icono } from '../../componentes/ui/Icono'
import { API_URL } from '../../config'
import { useSesionActiva } from '../../sesion/ganchos'
import { cuentasRecordadas } from '../../lib/cuentasRecordadas'
import { primerNombre } from '../../lib/formato'
import { PasoCredenciales, type Ingreso } from './PasoCredenciales'
import { PasoSegundoFactor } from './PasoSegundoFactor'

const MENSAJES: Record<MotivoCierre, string> = {
  inactividad: 'Cerramos tu sesión tras 5 minutos sin actividad. Ingresa otra vez.',
  expirada: 'Tu sesión terminó. Ingresa otra vez.',
  salida: 'Cerraste sesión de forma segura.',
}

// Login con teclado aleatorio + segundo factor (RNF-03, F-02).
export function PaginaIngreso() {
  const activa = useSesionActiva()
  const motivo = (useLocation().state as { motivo?: MotivoCierre } | null)?.motivo
  const [mfa, setMfa] = useState<Ingreso | null>(null)
  const consultas = useQueryClient()
  const [aviso, setAviso] = useState<string | null>(motivo ? MENSAJES[motivo] : null)

  const volver = useCallback((texto: string) => {
    setMfa(null)
    setAviso(texto)
  }, [])

  if (activa) return <Navigate to="/inicio" replace />

  const terminar = (token: TokenSalida) => {
    sesion.iniciar(token, mfa?.ref ?? null)
    if (mfa?.recordar) void recordarCuenta(mfa)
  }

  // Solo tras pasar el segundo factor: se guarda con el nombre que devuelve el banco.
  const recordarCuenta = async ({ ref, credenciales }: Ingreso) => {
    let nombre = ''
    try {
      const posicion = await obtenerPosicion()
      consultas.setQueryData(claves.posicion, posicion)
      nombre = primerNombre(posicion.nombres)
    } catch {
      // Sin nombre se muestra "Cliente"; la cuenta igual queda recordada.
    }
    await cuentasRecordadas?.recordar({ id: ref, nombre, ...credenciales }).catch(() => undefined)
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col gap-5 px-margen pt-segura pb-8">
      <div className="flex items-center justify-between pt-4">
        <ChipConexion />
        <span className="flex items-center gap-1 text-label-sm text-on-surface-variant">
          <Icono nombre="shield" className="text-[16px]" />
          Banca segura
        </span>
      </div>
      <header className="flex flex-col items-center gap-2 py-2 text-center">
        <span className="flex size-14 items-center justify-center rounded-lg bg-primary-container text-white shadow-nivel2">
          <Icono nombre="account_balance" className="text-[32px]" />
        </span>
        <h1 className="font-titulo text-headline-lg text-primary">Banco Amazónico</h1>
        <p className="flex items-center gap-1 text-label-md text-on-surface-variant">
          <Icono nombre="smart_toy" className="text-[18px] text-secondary" />
          Banca Móvil & Asistente IA
        </p>
      </header>

      {mfa ? (
        <PasoSegundoFactor
          login={mfa.login}
          refCliente={mfa.ref}
          alTerminar={terminar}
          alVolver={volver}
        />
      ) : (
        <PasoCredenciales aviso={aviso} alIngresar={setMfa} />
      )}

      <p className="flex gap-2 rounded-md bg-surface-container px-4 py-3 text-body-sm text-on-surface-variant">
        <Icono nombre="info" className="text-[18px] text-secondary" />
        <span>
          <strong>Recordatorio de seguridad:</strong> Banco Amazónico nunca te pedirá tu clave ni
          tus códigos por teléfono, correo o WhatsApp.
        </span>
      </p>
    </main>
  )
}

// Lo que de verdad usa la app: en el APK, HTTPS contra Caddy (solo TLS 1.3); en desarrollo, HTTP local.
function ChipConexion() {
  return API_URL.startsWith('https://') ? (
    <Chip tono="exito" icono="lock">
      TLS 1.3
    </Chip>
  ) : (
    <Chip tono="naranja" icono="code">
      Desarrollo local
    </Chip>
  )
}
