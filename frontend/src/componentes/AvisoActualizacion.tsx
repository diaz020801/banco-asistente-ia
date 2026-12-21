import { useEffect, useState } from 'react'
import { buscarActualizacion, type Actualizacion, VERSION_APP } from '../lib/actualizacion'
import { Icono } from './ui/Icono'

// Banda superior que avisa de una versión nueva del APK. El enlace abre la descarga en el
// navegador del celular; Android pide confirmar y la instala encima (misma firma, datos intactos).
export function AvisoActualizacion({ versionActual = VERSION_APP }: { versionActual?: number }) {
  const [nueva, setNueva] = useState<Actualizacion | null>(null)
  const [cerrado, setCerrado] = useState(false)

  useEffect(() => {
    let vigente = true
    void buscarActualizacion(versionActual).then((resultado) => {
      if (vigente) setNueva(resultado)
    })
    return () => {
      vigente = false
    }
  }, [versionActual])

  if (!nueva || cerrado) return null
  return (
    <output className="fixed block inset-x-0 top-0 z-50 mx-auto max-w-md bg-primary-container pt-segura text-white shadow-nivel1">
      <span className="flex items-center gap-3 px-margen py-3">
        <Icono nombre="system_update" className="text-[24px]" />
        <span className="flex-1 text-body-md">
          Hay una versión nueva de la app <span className="font-mono">({nueva.version})</span>
        </span>
        <a
          href={nueva.url}
          target="_blank"
          rel="noopener noreferrer"
          className="rounded-md bg-accion px-3 py-2 text-label-md text-white"
        >
          Actualizar
        </a>
        <button
          type="button"
          onClick={() => setCerrado(true)}
          className="rounded-full p-1 text-white/80"
        >
          <Icono nombre="close" />
          <span className="sr-only">Más tarde</span>
        </button>
      </span>
    </output>
  )
}
