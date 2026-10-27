import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { claves, obtenerPosicion, obtenerTarjetas } from '../api/banco'
import { bloquearTarjeta } from '../api/operaciones'
import type { EstadoBloqueo, EstadoTarjeta, Tarjeta as TarjetaBanco } from '../api/tipos'
import { ErrorCarga, Esqueleto } from '../componentes/EstadoCarga'
import { HojaConfirmacion } from '../componentes/HojaConfirmacion'
import { Plantilla } from '../componentes/Plantilla'
import { Chip } from '../componentes/ui/Chip'
import { Icono } from '../componentes/ui/Icono'

const ESTADOS: Record<EstadoTarjeta, { texto: string; tono: 'exito' | 'naranja' | 'critico' }> = {
  activa: { texto: 'Activa', tono: 'exito' },
  bloqueo_temporal: { texto: 'Bloqueo temporal', tono: 'naranja' },
  bloqueada: { texto: 'Bloqueada', tono: 'critico' },
}

// Transiciones que permite el backend (services/tarjetas.py). No hay desbloqueo desde la app.
const BLOQUEOS: Record<EstadoTarjeta, EstadoBloqueo[]> = {
  activa: ['bloqueo_temporal', 'bloqueada'],
  bloqueo_temporal: ['bloqueada'],
  bloqueada: [],
}

const ACCION: Record<EstadoBloqueo, { boton: string; explicacion: string }> = {
  bloqueo_temporal: {
    boton: 'Bloqueo temporal',
    explicacion: 'La tarjeta deja de funcionar para compras y retiros.',
  },
  bloqueada: {
    boton: 'Bloqueo definitivo',
    explicacion: 'La tarjeta queda anulada. No se puede revertir.',
  },
}

interface Pedido {
  tarjeta: TarjetaBanco
  tipo: EstadoBloqueo
}

// Transferir, pagar con QR y tarjetas con bloqueo confirmado por huella o TOTP (F-03, F-05).
export function Operaciones() {
  const consultas = useQueryClient()
  const tarjetas = useQuery({ queryKey: claves.tarjetas, queryFn: obtenerTarjetas })
  const posicion = useQuery({ queryKey: claves.posicion, queryFn: obtenerPosicion })
  const [pedido, setPedido] = useState<Pedido | null>(null)
  const [hecho, setHecho] = useState<string | null>(null)
  const nombreCuenta = (id: string) =>
    posicion.data?.cuentas.find((c) => c.id_cuenta === id)?.nombre

  const terminar = (actualizada: TarjetaBanco) => {
    consultas.setQueryData<TarjetaBanco[]>(claves.tarjetas, (lista) =>
      lista?.map((t) => (t.id_tarjeta === actualizada.id_tarjeta ? actualizada : t)),
    )
    setHecho(
      `Listo: la tarjeta •••• ${actualizada.ultimos4} quedó en ${ESTADOS[actualizada.estado].texto.toLowerCase()}.`,
    )
    setPedido(null)
  }

  return (
    <Plantilla titulo="Operaciones">
      <h1 className="font-titulo text-headline-lg text-primary">Operaciones</h1>
      <Link
        to="/transferir"
        className="flex items-center gap-3 rounded-lg border border-tinta/6 bg-surface-container-lowest p-4 shadow-nivel1 transition active:scale-[0.985]"
      >
        <span className="flex size-11 items-center justify-center rounded-md bg-accion text-white">
          <Icono nombre="send_money" />
        </span>
        <span className="flex flex-1 flex-col">
          <span className="font-titulo text-headline-sm text-primary">Transferir</span>
          <span className="text-body-sm text-on-surface-variant">
            A otra cuenta del banco, por CCI o número de cuenta
          </span>
        </span>
        <Icono nombre="chevron_right" className="text-on-surface-variant" />
      </Link>
      <Link
        to="/escanear"
        className="flex items-center gap-3 rounded-lg border border-tinta/6 bg-surface-container-lowest p-4 shadow-nivel1 transition active:scale-[0.985]"
      >
        <span className="flex size-11 items-center justify-center rounded-md bg-primary-container text-white">
          <Icono nombre="qr_code_scanner" />
        </span>
        <span className="flex flex-1 flex-col">
          <span className="font-titulo text-headline-sm text-primary">Pagar con QR</span>
          <span className="text-body-sm text-on-surface-variant">
            Escanea el QR de otra cuenta y digita el monto
          </span>
        </span>
        <Icono nombre="chevron_right" className="text-on-surface-variant" />
      </Link>

      <section aria-labelledby="titulo-tarjetas" className="flex flex-col gap-2">
        <h2 id="titulo-tarjetas" className="px-1 font-titulo text-headline-sm text-primary">
          Mis tarjetas
        </h2>
        {hecho && (
          <output className="block rounded bg-exito/10 px-4 py-3 text-body-md text-exito">
            {hecho}
          </output>
        )}
        {tarjetas.isPending ? (
          <Esqueleto alto="h-28" />
        ) : tarjetas.isError ? (
          <ErrorCarga error={tarjetas.error} reintentar={() => tarjetas.refetch()} />
        ) : tarjetas.data.length === 0 ? (
          <p className="text-body-md text-on-surface-variant">No tienes tarjetas.</p>
        ) : (
          <ul className="flex flex-col gap-4">
            {tarjetas.data.map((t) => (
              <TarjetaDebito
                key={t.id_tarjeta}
                tarjeta={t}
                cuenta={nombreCuenta(t.id_cuenta)}
                alPedir={(tipo) => {
                  setHecho(null)
                  setPedido({ tarjeta: t, tipo })
                }}
              />
            ))}
          </ul>
        )}
      </section>

      {pedido && (
        <HojaConfirmacion
          abierta
          titulo="Confirmar bloqueo"
          operacion={{
            tipo: 'bloqueo',
            id_tarjeta: pedido.tarjeta.id_tarjeta,
            estado: pedido.tipo,
          }}
          motivo={`Bloquear la tarjeta •••• ${pedido.tarjeta.ultimos4}`}
          textoConfirmar={`Confirmar ${ACCION[pedido.tipo].boton.toLowerCase()}`}
          ejecutar={(prueba) => bloquearTarjeta(pedido.tarjeta.id_tarjeta, pedido.tipo, prueba)}
          alTerminar={terminar}
          alCerrar={() => {
            setPedido(null)
            // Si hubo un 409 (ya estaba en ese estado) la lista se pone al día.
            void consultas.invalidateQueries({ queryKey: claves.tarjetas })
          }}
        >
          <div className="flex flex-col gap-1 rounded-md bg-surface-container-low p-4">
            <span className="font-titulo text-headline-sm text-primary">
              {ACCION[pedido.tipo].boton} · •••• {pedido.tarjeta.ultimos4}
            </span>
            <span className="text-body-md text-on-surface-variant">
              {ACCION[pedido.tipo].explicacion}
            </span>
          </div>
        </HojaConfirmacion>
      )}
    </Plantilla>
  )
}

// Tarjeta física en azul (DESIGN.md: degradado navy). Solo últimos 4 dígitos: el backend no
// guarda el número completo.
function TarjetaDebito({
  tarjeta,
  cuenta,
  alPedir,
}: {
  tarjeta: TarjetaBanco
  cuenta?: string
  alPedir: (tipo: EstadoBloqueo) => void
}) {
  const estado = ESTADOS[tarjeta.estado]
  const bloqueos = BLOQUEOS[tarjeta.estado]
  return (
    <li className="flex flex-col gap-3">
      <div className="flex flex-col gap-6 rounded-lg bg-linear-135 from-primary-container to-[#001b5e] p-5 text-white shadow-nivel2">
        <div className="flex items-start justify-between">
          <div className="flex flex-col">
            <span className="text-label-sm text-primary-fixed-dim uppercase">
              Tarjeta de débito
            </span>
            {cuenta && (
              <span className="text-body-sm text-surface-container-highest">{cuenta}</span>
            )}
          </div>
          <Chip tono={estado.tono} className="bg-white/90">
            {estado.texto}
          </Chip>
        </div>
        <div className="flex items-center justify-between">
          <span className="font-mono text-headline-sm tracking-widest">
            <span aria-hidden>•••• •••• •••• {tarjeta.ultimos4}</span>
            <span className="sr-only">Tarjeta terminada en {tarjeta.ultimos4}</span>
          </span>
          <Icono nombre="contactless" className="text-[28px] text-primary-fixed-dim" />
        </div>
      </div>
      {bloqueos.length > 0 && (
        <div className="grid grid-cols-2 gap-2">
          {bloqueos.map((tipo) => (
            <button
              key={tipo}
              type="button"
              onClick={() => alPedir(tipo)}
              className={`flex h-11 items-center justify-center gap-1.5 rounded-md text-label-md ${tipo === 'bloqueada' ? 'bg-critico/8 text-critico' : 'bg-naranja/10 text-secondary'} ${bloqueos.length === 1 ? 'col-span-2' : ''}`}
            >
              <Icono
                nombre={tipo === 'bloqueada' ? 'block' : 'credit_card_off'}
                className="text-[18px]"
              />
              <span aria-hidden>{ACCION[tipo].boton}</span>
              <span className="sr-only">{`${ACCION[tipo].boton} de la tarjeta ${tarjeta.ultimos4}`}</span>
            </button>
          ))}
        </div>
      )}
    </li>
  )
}
