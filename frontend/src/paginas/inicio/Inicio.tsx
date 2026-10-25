import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { claves, obtenerPosicion } from '../../api/banco'
import type { Cuenta } from '../../api/tipos'
import { ErrorCarga, Esqueleto } from '../../componentes/EstadoCarga'
import { Plantilla } from '../../componentes/Plantilla'
import { Icono } from '../../componentes/ui/Icono'
import { primerNombre } from '../../lib/formato'
import { useSaldosOcultos } from '../../lib/preferencias'
import { FilaCuenta, TarjetaCuentaPrincipal } from './TarjetaCuenta'
import { UltimosMovimientos } from './UltimosMovimientos'

// Posición consolidada (F-03): cuentas en S/ y US$, ocultar saldos, últimos movimientos.
export function Inicio() {
  const posicion = useQuery({ queryKey: claves.posicion, queryFn: obtenerPosicion })
  const [ocultos, alternarOcultos] = useSaldosOcultos()

  return (
    <Plantilla titulo="Inicio">
      <div className="flex flex-col">
        <span className="text-label-sm tracking-wider text-on-surface-variant uppercase">
          Bienvenido de nuevo
        </span>
        <h1 className="font-titulo text-headline-lg text-primary">
          {posicion.data ? `Hola, ${primerNombre(posicion.data.nombres)}` : 'Hola'}
        </h1>
      </div>

      <BannerAsistente />

      <section aria-labelledby="titulo-cuentas" className="flex flex-col gap-2">
        <div className="flex items-center justify-between px-1">
          <h2 id="titulo-cuentas" className="font-titulo text-headline-sm text-primary">
            Tus cuentas
          </h2>
          <button
            type="button"
            onClick={alternarOcultos}
            aria-pressed={ocultos}
            className="flex items-center gap-1 text-label-md text-secondary"
          >
            <Icono nombre={ocultos ? 'visibility' : 'visibility_off'} className="text-[18px]" />
            {ocultos ? 'Mostrar saldos' : 'Ocultar saldos'}
          </button>
        </div>
        {posicion.isPending ? (
          <Esqueleto alto="h-40" cantidad={2} />
        ) : posicion.isError ? (
          <ErrorCarga error={posicion.error} reintentar={() => posicion.refetch()} />
        ) : (
          <ListaCuentas cuentas={posicion.data.cuentas} oculto={ocultos} />
        )}
      </section>

      <AccesosRapidos />

      {posicion.data && (
        <UltimosMovimientos cuentas={ordenar(posicion.data.cuentas)} oculto={ocultos} />
      )}
    </Plantilla>
  )
}

// La cuenta en soles va primero: es la principal.
const ordenar = (cuentas: Cuenta[]) =>
  [...cuentas].sort((a, b) => Number(b.moneda === 'PEN') - Number(a.moneda === 'PEN'))

function ListaCuentas({ cuentas, oculto }: { cuentas: Cuenta[]; oculto: boolean }) {
  const [principal, ...resto] = ordenar(cuentas)
  if (!principal) {
    return <p className="text-body-md text-on-surface-variant">No tienes cuentas activas.</p>
  }
  return (
    <div className="flex flex-col gap-3">
      <TarjetaCuentaPrincipal cuenta={principal} oculto={oculto} />
      {resto.map((c) => (
        <FilaCuenta key={c.id_cuenta} cuenta={c} oculto={oculto} />
      ))}
    </div>
  )
}

function BannerAsistente() {
  return (
    <Link
      to="/asistente"
      className="relative overflow-hidden rounded-lg bg-linear-to-r from-primary via-primary-container to-secondary p-4 text-white shadow-nivel2 transition active:scale-[0.985]"
    >
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="flex size-10 shrink-0 items-center justify-center rounded-md bg-naranja">
            <Icono nombre="smart_toy" />
          </span>
          <div className="flex flex-col">
            <span className="font-titulo text-headline-sm">Asistente IA Amazónico</span>
            <span className="text-body-sm text-surface-container-highest">
              Consulta tu saldo, tus movimientos o bloquea una tarjeta conversando.
            </span>
          </div>
        </div>
        <Icono nombre="chevron_right" />
      </div>
    </Link>
  )
}

const ACCESOS = [
  { a: '/transferir', etiqueta: 'Transferir', icono: 'sync_alt' },
  { a: '/asistente', etiqueta: 'Asistente IA', icono: 'smart_toy', destacado: true },
  { a: '/operaciones', etiqueta: 'Bloquear tarjeta', icono: 'credit_card_off' },
  { a: '/seguridad', etiqueta: 'Huella y seguridad', icono: 'fingerprint' },
]

function AccesosRapidos() {
  return (
    <section aria-labelledby="titulo-accesos" className="flex flex-col gap-2">
      <h2 id="titulo-accesos" className="px-1 text-label-md text-on-surface-variant">
        Operaciones frecuentes
      </h2>
      <ul className="grid grid-cols-4 gap-2">
        {ACCESOS.map((a) => (
          <li key={a.a}>
            <Link to={a.a} className="flex flex-col items-center gap-1.5 text-center">
              <span
                className={`flex size-14 items-center justify-center rounded-lg shadow-nivel1 ${a.destacado ? 'bg-naranja text-white' : 'bg-surface-container-lowest text-primary'}`}
              >
                <Icono nombre={a.icono} />
              </span>
              <span className="text-label-sm text-tinta">{a.etiqueta}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
