import { useCallback, useState } from 'react'
import { Navigate, useLocation } from 'react-router'
import { sesion, type MotivoCierre } from '../../api/sesion'
import type { LoginSalida, TokenSalida } from '../../api/tipos'
import { Chip } from '../../componentes/ui/Chip'
import { Icono } from '../../componentes/ui/Icono'
import { API_URL } from '../../config'
import { useSesionActiva } from '../../sesion/ganchos'
import { PasoCredenciales } from './PasoCredenciales'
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
  const [mfa, setMfa] = useState<{ login: LoginSalida; ref: string } | null>(null)
  const [aviso, setAviso] = useState<string | null>(motivo ? MENSAJES[motivo] : null)

  const volver = useCallback((texto: string) => {
    setMfa(null)
    setAviso(texto)
  }, [])

  if (activa) return <Navigate to="/inicio" replace />

  const terminar = (token: TokenSalida) => sesion.iniciar(token, mfa?.ref ?? null)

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
          <Icono nombre="smart_toy" className="text-[18px] text-naranja" />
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
        <PasoCredenciales aviso={aviso} alIngresar={(login, ref) => setMfa({ login, ref })} />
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
