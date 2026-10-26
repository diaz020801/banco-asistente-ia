import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState, type FormEvent } from 'react'
import { claveDelAsesor, listarDerivaciones } from '../../api/asesor'
import { ErrorApi, mensajeParaCliente } from '../../api/errores'
import type { DerivacionDetalleSalida } from '../../api/tipos'
import { ErrorCarga, Esqueleto } from '../../componentes/EstadoCarga'
import { Plantilla } from '../../componentes/Plantilla'
import { Boton } from '../../componentes/ui/Boton'
import { Chip } from '../../componentes/ui/Chip'
import { Icono } from '../../componentes/ui/Icono'
import { Tarjeta } from '../../componentes/ui/Tarjeta'
import { formatearFechaMovimiento } from '../../lib/fechas'
import { claveBandeja, SONDEO_BANDEJA_MS } from './consultas'
import { DetalleDerivacion } from './DetalleDerivacion'

// Panel mínimo del asesor humano (F-08): bandeja de conversaciones derivadas por el asistente
// (confianza < 80 % o el cliente pidió un asesor), historial enmascarado, responder y cerrar.
export function PanelAsesor() {
  const [clave, setClave] = useState(() => claveDelAsesor.obtener())
  const [aviso, setAviso] = useState<string | null>(null)

  const salir = (motivo: string | null) => {
    claveDelAsesor.fijar(null)
    setClave(null)
    setAviso(motivo)
  }

  return (
    <Plantilla titulo="Panel del asesor" volverA="/seguridad" sinNavegacion>
      <h1 className="font-titulo text-headline-lg text-primary">Panel del asesor</h1>
      {clave ? (
        <Bandeja
          clave={clave}
          alRechazarClave={() => salir('La clave de asesor ya no es válida.')}
        />
      ) : (
        <FormularioClave
          aviso={aviso}
          alEntrar={(nueva) => {
            claveDelAsesor.fijar(nueva)
            setClave(nueva)
          }}
        />
      )}
    </Plantilla>
  )
}

function FormularioClave({
  aviso,
  alEntrar,
}: {
  aviso: string | null
  alEntrar: (clave: string) => void
}) {
  const [clave, setClave] = useState('')
  const consultas = useQueryClient()
  const entrar = useMutation({
    mutationFn: (c: string) => listarDerivaciones(c),
    onSuccess: (bandeja, c) => {
      consultas.setQueryData(claveBandeja, bandeja)
      alEntrar(c)
    },
  })
  const error = entrar.error
    ? entrar.error instanceof ErrorApi && entrar.error.status === 403
      ? 'Clave de asesor incorrecta.'
      : mensajeParaCliente(entrar.error)
    : aviso

  const enviar = (e: FormEvent) => {
    e.preventDefault()
    if (clave.trim()) entrar.mutate(clave.trim())
  }

  return (
    <Tarjeta className="flex flex-col gap-4">
      <p className="text-body-md text-on-surface-variant">
        Solo para personal del banco. Ingresa la clave de asesor (variable{' '}
        <code className="font-mono text-body-sm">ASESOR_CLAVE_B64</code> del backend). Se guarda
        solo mientras dure la sesión.
      </p>
      <form onSubmit={enviar} className="flex flex-col gap-3">
        <label className="flex flex-col gap-2">
          <span className="text-label-md text-on-surface-variant">Clave de asesor</span>
          <input
            type="password"
            autoComplete="off"
            value={clave}
            onChange={(e) => setClave(e.target.value)}
            className="h-12 rounded border-2 border-transparent bg-surface-container-low px-4 font-mono text-body-lg text-primary outline-none focus:border-primary-container"
          />
        </label>
        {error && (
          <p role="alert" className="text-body-sm text-critico">
            {error}
          </p>
        )}
        <Boton
          type="submit"
          icono="support_agent"
          cargando={entrar.isPending}
          disabled={!clave.trim()}
        >
          Entrar al panel
        </Boton>
      </form>
    </Tarjeta>
  )
}

function Bandeja({ clave, alRechazarClave }: { clave: string; alRechazarClave: () => void }) {
  const [elegida, setElegida] = useState<string | null>(null)
  const bandeja = useQuery({
    queryKey: claveBandeja,
    queryFn: () => listarDerivaciones(clave, true),
    refetchInterval: SONDEO_BANDEJA_MS,
  })

  const rechazada = bandeja.error instanceof ErrorApi && bandeja.error.status === 403
  useEffect(() => {
    if (rechazada) alRechazarClave()
  }, [rechazada, alRechazarClave])

  if (rechazada) return null
  const derivacion = bandeja.data?.find((d) => d.id_derivacion === elegida)
  if (derivacion) {
    return (
      <DetalleDerivacion clave={clave} derivacion={derivacion} alVolver={() => setElegida(null)} />
    )
  }
  if (bandeja.isPending) return <Esqueleto alto="h-20" cantidad={3} />
  if (bandeja.isError)
    return <ErrorCarga error={bandeja.error} reintentar={() => bandeja.refetch()} />
  return <ListaDerivaciones derivaciones={bandeja.data} alElegir={setElegida} />
}

const ESTADO: Record<
  DerivacionDetalleSalida['estado'],
  { texto: string; tono: 'naranja' | 'exito' | 'neutro' }
> = {
  pendiente: { texto: 'Pendiente', tono: 'naranja' },
  atendida: { texto: 'Atendida', tono: 'exito' },
  cerrada: { texto: 'Cerrada', tono: 'neutro' },
}

function ListaDerivaciones({
  derivaciones,
  alElegir,
}: {
  derivaciones: DerivacionDetalleSalida[]
  alElegir: (id: string) => void
}) {
  if (derivaciones.length === 0) {
    return (
      <Tarjeta className="flex flex-col items-center gap-2 py-8 text-center">
        <Icono nombre="inbox" className="text-[36px] text-outline" />
        <p className="text-body-md text-on-surface-variant">No hay conversaciones derivadas.</p>
      </Tarjeta>
    )
  }
  return (
    <section aria-labelledby="titulo-bandeja" className="flex flex-col gap-2">
      <h2 id="titulo-bandeja" className="px-1 text-label-md text-on-surface-variant">
        {derivaciones.length}{' '}
        {derivaciones.length === 1 ? 'conversación abierta' : 'conversaciones abiertas'}
      </h2>
      <ul className="flex flex-col gap-2">
        {derivaciones.map((d) => {
          const ultimo = d.mensajes.findLast((m) => m.rol === 'cliente')
          return (
            <li key={d.id_derivacion}>
              <button
                type="button"
                onClick={() => alElegir(d.id_derivacion)}
                className="flex w-full flex-col gap-1.5 rounded-lg border border-tinta/6 bg-surface-container-lowest p-4 text-left shadow-nivel1 transition active:scale-[0.985]"
              >
                <span className="flex items-center justify-between gap-2">
                  <span className="text-label-md text-primary">{d.motivo}</span>
                  <Chip tono={ESTADO[d.estado].tono}>{ESTADO[d.estado].texto}</Chip>
                </span>
                {ultimo && (
                  <span className="line-clamp-2 text-body-md text-tinta">
                    {ultimo.contenido_enmascarado}
                  </span>
                )}
                <span className="text-body-sm text-on-surface-variant">
                  {formatearFechaMovimiento(d.fecha)} · {d.mensajes.length} mensajes
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
