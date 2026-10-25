import { useMutation } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { pedirDesafio } from '../api/auth'
import { ErrorApi, mensajeParaCliente } from '../api/errores'
import { sesion } from '../api/sesion'
import type { Operacion, PruebaMfa } from '../api/tipos'
import { dispositivos, ErrorHuella, firmarConHuella, obtenerHuella } from '../lib/huella'
import { Boton } from './ui/Boton'
import { Chip } from './ui/Chip'
import { EntradaCodigo } from './ui/EntradaCodigo'
import { HojaInferior } from './ui/HojaInferior'
import { Icono } from './ui/Icono'

// F-05: confirmación con segundo factor (step-up) de lo que mueve dinero o bloquea.
// Con huella, el desafío se pide ligado a la operación EXACTA: una firma para "S/ 10 a Ana" no sirve
// para otra cosa (403). La operación la ejecuta el backend; la app solo entrega la prueba.

interface Props<T> {
  abierta: boolean
  titulo: string
  operacion: Operacion
  // Subtítulo del diálogo de huella de Android.
  motivo: string
  textoConfirmar: string
  // Resumen de lo que se va a confirmar.
  children: ReactNode
  ejecutar: (prueba: PruebaMfa) => Promise<T>
  alTerminar: (resultado: T) => void
  alCerrar: () => void
}

export function HojaConfirmacion<T>({ abierta, titulo, alCerrar, ...resto }: Props<T>) {
  const [ocupada, setOcupada] = useState(false)
  return (
    <HojaInferior abierta={abierta} titulo={titulo} alCerrar={ocupada ? undefined : alCerrar}>
      <Contenido {...resto} alOcupar={setOcupada} />
    </HojaInferior>
  )
}

type PropsContenido<T> = Omit<Props<T>, 'abierta' | 'titulo' | 'alCerrar'> & {
  alOcupar: (ocupada: boolean) => void
}

// Vive solo mientras la hoja está abierta: al cerrarla se pierde el código escrito.
function Contenido<T>(props: PropsContenido<T>) {
  const ref = sesion.referencia()
  const huella = obtenerHuella()
  const [idDispositivo, setIdDispositivo] = useState(() => (ref ? dispositivos.obtener(ref) : null))
  const conHuella = !!(ref && huella && idDispositivo)
  const [metodo, setMetodo] = useState<'huella' | 'totp'>(conHuella ? 'huella' : 'totp')
  const [aviso, setAviso] = useState<string | null>(null)

  const perderHuella = () => {
    if (ref) {
      dispositivos.olvidar(ref)
      void huella?.borrarClave(ref)
    }
    setIdDispositivo(null)
    setMetodo('totp')
    setAviso('La huella de este celular cambió o se desactivó. Confirma con tu código TOTP.')
  }

  return (
    <div className="flex flex-col gap-4">
      <Chip tono="biometria" icono="verified_user" className="self-start">
        Segundo factor requerido
      </Chip>
      {props.children}
      {aviso && (
        <output className="block rounded bg-primary-fixed px-4 py-3 text-body-sm">{aviso}</output>
      )}
      {metodo === 'huella' && conHuella ? (
        <ConHuella
          {...props}
          idDispositivo={idDispositivo}
          refCliente={ref}
          alPerderHuella={perderHuella}
          alUsarTotp={() => setMetodo('totp')}
        />
      ) : (
        <ConTotp {...props} alUsarHuella={conHuella ? () => setMetodo('huella') : undefined} />
      )}
    </div>
  )
}

function useEjecucion<T>({ ejecutar, alTerminar, alOcupar }: PropsContenido<T>) {
  return useMutation({
    mutationFn: async (obtenerPrueba: () => Promise<PruebaMfa>) => {
      alOcupar(true)
      try {
        return await ejecutar(await obtenerPrueba())
      } finally {
        alOcupar(false)
      }
    },
    onSuccess: alTerminar,
  })
}

function ConTotp<T>(props: PropsContenido<T> & { alUsarHuella?: () => void }) {
  const [codigo, setCodigo] = useState('')
  const ejecucion = useEjecucion(props)
  const confirmar = (c: string) =>
    ejecucion.mutate(async () => ({ metodo: 'totp', codigo_totp: c }), {
      onError: () => setCodigo(''),
    })

  return (
    <div className="flex flex-col gap-4">
      <EntradaCodigo
        etiqueta="Código de 6 dígitos de tu app autenticadora"
        valor={codigo}
        alCambiar={setCodigo}
        error={ejecucion.error ? mensajeParaCliente(ejecucion.error) : null}
        deshabilitado={ejecucion.isPending}
      />
      <Boton
        ancho
        icono="lock"
        cargando={ejecucion.isPending}
        disabled={codigo.length !== 6}
        onClick={() => confirmar(codigo)}
      >
        {props.textoConfirmar}
      </Boton>
      {props.alUsarHuella && (
        <Boton variante="fantasma" icono="fingerprint" onClick={props.alUsarHuella}>
          Usar mi huella
        </Boton>
      )}
    </div>
  )
}

interface PropsHuella {
  idDispositivo: string | null
  refCliente: string | null
  alPerderHuella: () => void
  alUsarTotp: () => void
}

function ConHuella<T>(props: PropsContenido<T> & PropsHuella) {
  const huella = obtenerHuella()!
  const ejecucion = useEjecucion(props)
  const [aviso, setAviso] = useState<string | null>(null)

  const confirmar = () => {
    setAviso(null)
    ejecucion.mutate(
      async () => {
        const desafio = await pedirDesafio(props.idDispositivo!, undefined, props.operacion)
        const firma = await firmarConHuella(huella, props.refCliente!, desafio.valor, props.motivo)
        return { metodo: 'biometria', id_desafio: desafio.id_desafio, firma }
      },
      { onError: manejarError },
    )
  }

  const manejarError = (error: Error) => {
    const sinClave = error instanceof ErrorHuella && error.motivo === 'sin_clave'
    const sinDispositivo = error instanceof ErrorApi && error.status === 404 && esDelDesafio(error)
    if (sinClave || sinDispositivo) return props.alPerderHuella()
    if (error instanceof ErrorHuella) {
      setAviso(error.motivo === 'fallo' ? 'No se reconoció la huella. Inténtalo otra vez.' : null)
    }
  }

  const error =
    ejecucion.error && !(ejecucion.error instanceof ErrorHuella)
      ? mensajeParaCliente(ejecucion.error)
      : aviso

  return (
    <div className="flex flex-col items-center gap-3">
      <span className="flex size-20 items-center justify-center rounded-full bg-primary-container text-naranja ring-8 ring-naranja/15">
        <Icono nombre="fingerprint" className="text-[48px]" />
      </span>
      <p className="text-center text-body-md text-on-surface-variant">
        Tu huella firma esta operación y solo esta.
      </p>
      {error && (
        <p role="alert" className="text-center text-body-sm text-critico">
          {error}
        </p>
      )}
      <Boton ancho icono="fingerprint" cargando={ejecucion.isPending} onClick={confirmar}>
        {huella.tipo === 'simulada' ? 'Simular huella (desarrollo)' : 'Autorizar con huella'}
      </Boton>
      <Boton variante="fantasma" icono="pin" onClick={props.alUsarTotp}>
        Ingresar código TOTP
      </Boton>
    </div>
  )
}

// El 404 del desafío dice "Dispositivo no encontrado"; un 404 de la operación (tarjeta o cuenta
// que no existe) no debe borrar la huella.
const esDelDesafio = (error: ErrorApi) =>
  typeof error.detalle === 'string' && /dispositivo/i.test(error.detalle)
