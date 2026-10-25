import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { cerrarDerivacion, responderDerivacion } from '../../api/asesor'
import { mensajeParaCliente } from '../../api/errores'
import type { DerivacionDetalleSalida, MensajeSalida } from '../../api/tipos'
import { Boton } from '../../componentes/ui/Boton'
import { Chip } from '../../componentes/ui/Chip'
import { formatearFechaMovimiento } from '../../lib/fechas'
import { TextoConMarcadores } from '../asistente/Burbujas'
import { claveBandeja } from './consultas'

interface Props {
  clave: string
  derivacion: DerivacionDetalleSalida
  alVolver: () => void
}

const QUIEN: Record<MensajeSalida['rol'], string> = {
  cliente: 'Cliente',
  asistente: 'Asistente',
  asesor: 'Asesor',
}

const ESTILO: Record<MensajeSalida['rol'], string> = {
  cliente: 'self-end bg-primary-container text-white',
  asistente: 'self-start border-l-2 border-naranja bg-burbuja-ia text-tinta',
  asesor: 'self-start bg-secondary-fixed text-tinta',
}

// El asesor ve el historial ENMASCARADO (RNF-02): los datos personales no le llegan.
export function DetalleDerivacion({ clave, derivacion: d, alVolver }: Props) {
  const consultas = useQueryClient()
  const [texto, setTexto] = useState('')
  const refrescar = () => consultas.invalidateQueries({ queryKey: claveBandeja })

  const responder = useMutation({
    mutationFn: (contenido: string) => responderDerivacion(clave, d.id_derivacion, contenido),
    onSuccess: () => {
      setTexto('')
      void refrescar()
    },
  })
  const cerrar = useMutation({
    mutationFn: () => cerrarDerivacion(clave, d.id_derivacion),
    onSuccess: () => {
      void refrescar()
      alVolver()
    },
  })

  const enviar = (e: FormEvent) => {
    e.preventDefault()
    if (texto.trim()) responder.mutate(texto.trim())
  }
  const error = responder.error ?? cerrar.error

  return (
    <section aria-label="Conversación derivada" className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2">
        <Boton variante="fantasma" icono="arrow_back" onClick={alVolver}>
          Bandeja
        </Boton>
        <Chip tono={d.estado === 'pendiente' ? 'naranja' : 'exito'}>{d.estado}</Chip>
      </div>
      <p className="text-body-md text-on-surface-variant">
        <strong className="text-primary">Motivo:</strong> {d.motivo}
      </p>
      <Chip tono="mascara" icono="shield" mayusculas={false} className="self-start">
        Historial enmascarado: no se muestran datos personales
      </Chip>
      <ol className="flex flex-col gap-3" aria-label="Historial">
        {d.mensajes.map((m) => (
          <li
            key={m.id_mensaje}
            className={`flex max-w-[90%] flex-col gap-1 rounded-lg px-4 py-3 ${ESTILO[m.rol]}`}
          >
            <span className="text-label-sm opacity-80">
              {QUIEN[m.rol]} · {formatearFechaMovimiento(m.fecha)}
            </span>
            <span className="text-body-md whitespace-pre-wrap">
              <TextoConMarcadores texto={m.contenido_enmascarado} oscuro={m.rol === 'cliente'} />
            </span>
          </li>
        ))}
      </ol>
      <form onSubmit={enviar} className="flex flex-col gap-2">
        <label className="flex flex-col gap-2">
          <span className="text-label-md text-on-surface-variant">Responder al cliente</span>
          <textarea
            rows={3}
            maxLength={1000}
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            className="resize-none rounded-lg border border-divisor bg-surface-container-lowest px-4 py-3 text-body-lg outline-none focus:border-primary-container"
          />
        </label>
        {error && (
          <p role="alert" className="text-body-sm text-critico">
            {mensajeParaCliente(error)}
          </p>
        )}
        <div className="grid grid-cols-2 gap-2">
          <Boton
            variante="secundario"
            className="h-13"
            icono="task_alt"
            cargando={cerrar.isPending}
            onClick={() => cerrar.mutate()}
          >
            Cerrar atención
          </Boton>
          <Boton type="submit" icono="send" cargando={responder.isPending} disabled={!texto.trim()}>
            Enviar
          </Boton>
        </div>
      </form>
    </section>
  )
}
