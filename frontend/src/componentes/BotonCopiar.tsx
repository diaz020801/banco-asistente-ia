import { useEffect, useState } from 'react'
import { Icono } from './ui/Icono'

// Copia un texto (CCI) al portapapeles y lo confirma por 2 s.
export function BotonCopiar({ texto, etiqueta }: { texto: string; etiqueta: string }) {
  const [copiado, setCopiado] = useState(false)
  useEffect(() => {
    if (!copiado) return
    const id = setTimeout(() => setCopiado(false), 2000)
    return () => clearTimeout(id)
  }, [copiado])

  const copiar = async () => {
    try {
      await navigator.clipboard.writeText(texto)
      setCopiado(true)
    } catch {
      // Sin permiso de portapapeles: el CCI sigue visible para copiarlo a mano.
    }
  }

  return (
    <button
      type="button"
      onClick={copiar}
      aria-label={copiado ? 'Copiado' : etiqueta}
      className="rounded-full p-2 text-primary"
    >
      <Icono nombre={copiado ? 'check' : 'content_copy'} className="text-[18px]" />
    </button>
  )
}
