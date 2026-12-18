import { useCallback, useEffect, useRef, useState, type ChangeEvent, type RefObject } from 'react'
import { useNavigate } from 'react-router'
import { Plantilla } from '../../componentes/Plantilla'
import { Icono } from '../../componentes/ui/Icono'
import { abrirCamara, leerArchivo, leerCuadro } from '../../lib/camara'
import { leerQr } from '../../lib/qr'

type Estado = 'abriendo' | 'leyendo' | 'sin_camara'

const INTERVALO_MS = 250
const AVISOS = {
  ajeno: 'Este QR no es de una cuenta del Banco Amazónico.',
  sinQr: 'No encontramos un código QR en esa imagen.',
  imagen: 'No pudimos abrir esa imagen.',
}

// Pagar con QR, al estilo Yape: escanear → la transferencia se abre con el CCI y la moneda del QR
// → el cliente ve el titular, digita el monto y confirma con huella o TOTP.
export function EscanearQr() {
  const navegar = useNavigate()
  const video = useRef<HTMLVideoElement>(null)
  const [estado, setEstado] = useState<Estado>('abriendo')
  const [aviso, setAviso] = useState<string | null>(null)

  // true si el texto era un QR del banco (y ya se fue a la transferencia).
  const usar = useCallback(
    (texto: string): boolean => {
      const destino = leerQr(texto)
      if (!destino) {
        setAviso(AVISOS.ajeno)
        return false
      }
      void navegar(`/transferir?cci=${destino.cci}&moneda=${destino.moneda}`, { replace: true })
      return true
    },
    [navegar],
  )

  useEffect(() => {
    const el = video.current
    if (!el) return
    let activo = true
    let detener: (() => void) | undefined
    let temporizador: number | undefined
    const buscar = () => {
      const texto = activo ? leerCuadro(el) : null
      if (texto !== null && usar(texto)) return
      if (activo) temporizador = window.setTimeout(buscar, INTERVALO_MS)
    }
    abrirCamara(el)
      .then((parar) => {
        detener = parar
        if (!activo) return parar()
        setEstado('leyendo')
        buscar()
      })
      .catch(() => activo && setEstado('sin_camara'))
    return () => {
      activo = false
      window.clearTimeout(temporizador)
      detener?.()
    }
  }, [usar])

  const elegirImagen = async (e: ChangeEvent<HTMLInputElement>) => {
    const archivo = e.target.files?.[0]
    e.target.value = ''
    if (!archivo) return
    try {
      const texto = await leerArchivo(archivo)
      if (texto === null) setAviso(AVISOS.sinQr)
      else usar(texto)
    } catch {
      setAviso(AVISOS.imagen)
    }
  }

  return (
    <Plantilla titulo="Pagar con QR" volverA="/operaciones">
      <h1 className="font-titulo text-headline-lg text-primary">Pagar con QR</h1>
      <Visor video={video} estado={estado} />
      <p className="text-body-md text-on-surface-variant">
        Apunta la cámara al QR de la cuenta a la que quieres transferir. Antes de pagar verás el
        nombre del titular.
      </p>
      {aviso && (
        <p role="alert" className="rounded bg-critico/8 px-4 py-3 text-body-md text-critico">
          {aviso}
        </p>
      )}
      <label className="flex h-11 cursor-pointer items-center justify-center gap-2 rounded-md bg-primary-container/8 text-label-md text-primary-container has-focus-visible:outline-2">
        <Icono nombre="image" className="text-[18px]" />
        Elegir imagen del QR
        <input type="file" accept="image/*" className="sr-only" onChange={elegirImagen} />
      </label>
    </Plantilla>
  )
}

function Visor({ video, estado }: { video: RefObject<HTMLVideoElement | null>; estado: Estado }) {
  return (
    <div className="relative aspect-square overflow-hidden rounded-lg bg-tinta">
      <video ref={video} muted playsInline aria-hidden className="size-full object-cover" />
      {estado === 'leyendo' && (
        <span aria-hidden className="absolute inset-[15%] rounded-lg border-4 border-white/80" />
      )}
      {estado !== 'leyendo' && (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 p-6 text-center text-white">
          <Icono nombre={estado === 'abriendo' ? 'photo_camera' : 'no_photography'} />
          <span className="text-body-md">
            {estado === 'abriendo'
              ? 'Abriendo la cámara…'
              : 'No pudimos usar la cámara. Revisa el permiso de la app o elige una imagen del QR.'}
          </span>
        </div>
      )}
    </div>
  )
}
