import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { enrolarTotp, pedirDesafio, verificarBiometria, verificarTotp } from '../../api/auth'
import { ErrorApi } from '../../api/errores'
import type { LoginSalida, TokenSalida } from '../../api/tipos'
import { Boton } from '../../componentes/ui/Boton'
import { Chip } from '../../componentes/ui/Chip'
import { EntradaCodigo } from '../../componentes/ui/EntradaCodigo'
import { Icono } from '../../componentes/ui/Icono'
import { Tarjeta } from '../../componentes/ui/Tarjeta'
import { dispositivos, ErrorHuella, firmarConHuella, obtenerHuella } from '../../lib/huella'
import { mensajeDeIngreso } from './validacion'

interface Props {
  login: LoginSalida
  refCliente: string
  alTerminar: (token: TokenSalida) => void
  // Venció el token_mfa o la cuenta se bloqueó: volver a las credenciales con un aviso.
  alVolver: (aviso: string) => void
}

type Metodo = 'totp' | 'huella'

export function PasoSegundoFactor({ login, refCliente, alTerminar, alVolver }: Props) {
  const restante = useCuentaRegresiva(login.expira_en_s)
  const idDispositivo = dispositivos.obtener(refCliente)
  const conHuella = login.metodos_mfa.includes('biometria') && !!idDispositivo && !!obtenerHuella()
  const [metodo, setMetodo] = useState<Metodo>(conHuella ? 'huella' : 'totp')
  const [avisoHuella, setAvisoHuella] = useState<string | null>(null)
  const perderHuella = () => {
    setAvisoHuella(
      'La huella de este celular cambió o se desactivó. Ingresa con tu código y vuelve a activarla en Seguridad.',
    )
    setMetodo('totp')
  }

  useEffect(() => {
    if (restante === 0) alVolver('Se acabó el tiempo para el segundo factor. Ingresa otra vez.')
  }, [restante, alVolver])

  const alFallar = (error: unknown) => {
    // 403: la cuenta se bloqueó por intentos; el token_mfa ya no sirve.
    if (error instanceof ErrorApi && error.status === 403) alVolver(mensajeDeIngreso(error))
  }

  return (
    <Tarjeta className="flex flex-col gap-5 p-5">
      <div className="flex items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 font-titulo text-headline-md text-primary">
          <Icono nombre="verified_user" className="text-secondary" />
          Segundo factor
        </h2>
        <Chip tono={restante <= 30 ? 'critico' : 'neutro'} icono="timer">
          <span className="tabular">{restante} s</span>
        </Chip>
      </div>

      {login.requiere_enrolar_totp ? (
        <PanelEnrolar tokenMfa={login.token_mfa} alTerminar={alTerminar} alFallar={alFallar} />
      ) : (
        <>
          {conHuella && <SelectorMetodo metodo={metodo} setMetodo={setMetodo} />}
          {metodo === 'huella' && idDispositivo ? (
            <PanelHuella
              tokenMfa={login.token_mfa}
              refCliente={refCliente}
              idDispositivo={idDispositivo}
              alTerminar={alTerminar}
              alFallar={alFallar}
              alPerderHuella={perderHuella}
            />
          ) : (
            <>
              {avisoHuella && (
                <output className="block rounded bg-primary-fixed px-4 py-3 text-body-sm">
                  {avisoHuella}
                </output>
              )}
              <PanelTotp tokenMfa={login.token_mfa} alTerminar={alTerminar} alFallar={alFallar} />
            </>
          )}
        </>
      )}
    </Tarjeta>
  )
}

function useCuentaRegresiva(segundos: number): number {
  const [fin] = useState(() => Date.now() + segundos * 1000)
  const [restante, setRestante] = useState(segundos)
  useEffect(() => {
    const id = setInterval(() => {
      setRestante(Math.max(0, Math.ceil((fin - Date.now()) / 1000)))
    }, 1000)
    return () => clearInterval(id)
  }, [fin])
  return restante
}

function SelectorMetodo({ metodo, setMetodo }: { metodo: Metodo; setMetodo: (m: Metodo) => void }) {
  const opciones: { valor: Metodo; etiqueta: string; icono: string }[] = [
    { valor: 'huella', etiqueta: 'Huella', icono: 'fingerprint' },
    { valor: 'totp', etiqueta: 'Código TOTP', icono: 'pin' },
  ]
  return (
    <div role="tablist" className="grid grid-cols-2 gap-1 rounded-md bg-surface-container p-1">
      {opciones.map((o) => (
        <button
          key={o.valor}
          type="button"
          role="tab"
          aria-selected={metodo === o.valor}
          onClick={() => setMetodo(o.valor)}
          className="flex h-10 items-center justify-center gap-2 rounded text-label-md text-on-surface-variant aria-selected:bg-surface-container-lowest aria-selected:text-primary aria-selected:shadow-nivel1"
        >
          <Icono nombre={o.icono} className="text-[18px]" />
          {o.etiqueta}
        </button>
      ))}
    </div>
  )
}

interface PropsPanel {
  tokenMfa: string
  alTerminar: (token: TokenSalida) => void
  alFallar: (error: unknown) => void
}

function PanelTotp({ tokenMfa, alTerminar, alFallar, titulo }: PropsPanel & { titulo?: string }) {
  const [codigo, setCodigo] = useState('')
  const verificar = useMutation({
    mutationFn: (c: string) => verificarTotp(tokenMfa, c),
    onSuccess: alTerminar,
    onError: (error) => {
      setCodigo('')
      alFallar(error)
    },
  })
  return (
    <div className="flex flex-col gap-4">
      <EntradaCodigo
        etiqueta={titulo ?? 'Código de 6 dígitos de tu app autenticadora'}
        valor={codigo}
        alCambiar={setCodigo}
        alCompletar={(c) => verificar.mutate(c)}
        error={verificar.error ? mensajeDeIngreso(verificar.error) : null}
        deshabilitado={verificar.isPending}
      />
      <Boton
        ancho
        cargando={verificar.isPending}
        disabled={codigo.length !== 6}
        onClick={() => verificar.mutate(codigo)}
      >
        Verificar
      </Boton>
    </div>
  )
}

function PanelEnrolar({ tokenMfa, alTerminar, alFallar }: PropsPanel) {
  // Una sola llamada por token_mfa: cada enrolamiento genera un secreto nuevo.
  const enrolamiento = useQuery({
    queryKey: ['enrolar-totp', tokenMfa],
    queryFn: () => enrolarTotp(tokenMfa),
    staleTime: Infinity,
  })
  if (enrolamiento.isPending) return <p className="text-body-md">Generando tu token digital…</p>
  if (enrolamiento.isError) {
    return (
      <p role="alert" className="text-body-md text-critico">
        {mensajeDeIngreso(enrolamiento.error)}
      </p>
    )
  }
  const secreto = new URL(enrolamiento.data.otpauth_uri).searchParams.get('secret') ?? ''
  return (
    <div className="flex flex-col gap-4">
      <p className="text-body-md text-on-surface-variant">
        Es tu primer ingreso: activa tu token digital. Escanea el código con Google Authenticator (u
        otra app similar) y escribe el código que aparece.
      </p>
      <img
        src={`data:image/png;base64,${enrolamiento.data.qr_png_base64}`}
        alt="Código QR para activar el token digital"
        className="mx-auto size-48 rounded border border-divisor"
      />
      <a
        href={enrolamiento.data.otpauth_uri}
        className="text-center text-label-md text-secondary underline"
      >
        ¿Estás en este celular? Abrir en mi app autenticadora
      </a>
      <p className="text-center text-body-sm text-on-surface-variant">
        O escribe esta clave a mano:{' '}
        <span className="font-mono break-all text-primary select-all">{secreto}</span>
      </p>
      <PanelTotp
        tokenMfa={tokenMfa}
        alTerminar={alTerminar}
        alFallar={alFallar}
        titulo="Código que muestra tu app"
      />
    </div>
  )
}

interface PropsHuella extends PropsPanel {
  refCliente: string
  idDispositivo: string
  alPerderHuella: () => void
}

function PanelHuella({
  tokenMfa,
  refCliente,
  idDispositivo,
  alTerminar,
  alFallar,
  alPerderHuella,
}: PropsHuella) {
  const huella = obtenerHuella()!
  const [aviso, setAviso] = useState<string | null>(null)
  const ingresar = useMutation({
    mutationFn: async () => {
      const desafio = await pedirDesafio(idDispositivo, tokenMfa)
      const firma = await firmarConHuella(huella, refCliente, desafio.valor, 'Ingresar a tu cuenta')
      return verificarBiometria(tokenMfa, desafio.id_desafio, firma)
    },
    onSuccess: alTerminar,
    onError: (error) => {
      if (error instanceof ErrorHuella) return manejarFalloHuella(error)
      if (error instanceof ErrorApi && error.status === 404) return olvidar()
      alFallar(error)
    },
  })

  // La huella del celular cambió (o el dispositivo ya no existe): hay que volver a activarla.
  const olvidar = () => {
    dispositivos.olvidar(refCliente)
    void huella.borrarClave(refCliente)
    alPerderHuella()
  }
  const manejarFalloHuella = (error: ErrorHuella) => {
    if (error.motivo === 'sin_clave') return olvidar()
    setAviso(error.motivo === 'cancelada' ? null : 'No se reconoció la huella. Inténtalo otra vez.')
  }

  const error =
    ingresar.error && !(ingresar.error instanceof ErrorHuella)
      ? mensajeDeIngreso(ingresar.error)
      : aviso
  return (
    <div className="flex flex-col items-center gap-4 py-2">
      <span className="flex size-24 items-center justify-center rounded-full bg-primary-container text-naranja ring-8 ring-naranja/15">
        <Icono nombre="fingerprint" className="text-[56px]" />
      </span>
      <p className="text-center text-body-md text-on-surface-variant">
        Tu huella libera la clave guardada en este celular y firma el ingreso.
      </p>
      {error && (
        <p role="alert" className="text-center text-body-sm text-critico">
          {error}
        </p>
      )}
      <Boton
        ancho
        icono="fingerprint"
        cargando={ingresar.isPending}
        onClick={() => ingresar.mutate()}
      >
        {huella.tipo === 'simulada' ? 'Simular huella (desarrollo)' : 'Ingresar con huella'}
      </Boton>
    </div>
  )
}
