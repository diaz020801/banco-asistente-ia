import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import type { TipoDocumento } from '../../api/tipos'
import { HojaInferior } from '../../componentes/ui/HojaInferior'
import { Icono } from '../../componentes/ui/Icono'
import {
  claveCuentasRecordadas,
  cuentasRecordadas,
  ultimos4,
  type CuentaRecordada,
} from '../../lib/cuentasRecordadas'

const ETIQUETA_DOCUMENTO: Record<TipoDocumento, string> = { DNI: 'DNI', CE: 'C.E.', RUC: 'RUC' }

// Solo el nombre y los últimos 4 dígitos: el documento y la tarjeta completos no se muestran.
function Resumen({ cuenta }: { cuenta: CuentaRecordada }) {
  return (
    <span className="flex min-w-0 flex-1 flex-col text-left">
      <span className="truncate font-titulo text-headline-sm text-primary">
        {cuenta.nombre || 'Cliente'}
      </span>
      <span className="font-mono text-telemetria text-on-surface-variant">
        {ETIQUETA_DOCUMENTO[cuenta.tipo_documento]} · Tarjeta •••• {ultimos4(cuenta.numero_tarjeta)}
      </span>
    </span>
  )
}

function Avatar() {
  return (
    <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-primary-fixed text-primary">
      <Icono nombre="person" />
    </span>
  )
}

export function CuentaElegida({
  cuenta,
  alAgregar,
}: {
  cuenta: CuentaRecordada
  alAgregar: () => void
}) {
  const [abierta, setAbierta] = useState(false)
  return (
    <>
      <div className="flex items-center gap-3 rounded-md border border-divisor p-3">
        <Avatar />
        <Resumen cuenta={cuenta} />
        <button
          type="button"
          onClick={() => setAbierta(true)}
          className="text-label-md text-secondary"
        >
          Cambiar
        </button>
      </div>
      <HojaInferior abierta={abierta} titulo="Cuentas guardadas" alCerrar={() => setAbierta(false)}>
        <ListaCuentas
          elegida={cuenta.id}
          alTerminar={() => setAbierta(false)}
          alAgregar={() => {
            setAbierta(false)
            alAgregar()
          }}
        />
      </HojaInferior>
    </>
  )
}

function ListaCuentas({
  elegida,
  alTerminar,
  alAgregar,
}: {
  elegida: string
  alTerminar: () => void
  alAgregar: () => void
}) {
  const consultas = useQueryClient()
  const guardadas = consultas.getQueryData<{ cuentas: CuentaRecordada[] }>(claveCuentasRecordadas)
  const refrescar = () => consultas.invalidateQueries({ queryKey: claveCuentasRecordadas })

  const elegir = async (id: string) => {
    await cuentasRecordadas?.elegir(id)
    await refrescar()
    alTerminar()
  }
  const olvidar = async (id: string) => {
    await cuentasRecordadas?.olvidar(id)
    await refrescar()
  }

  return (
    <div className="flex flex-col gap-3">
      <ul className="flex flex-col divide-y divide-divisor">
        {(guardadas?.cuentas ?? []).map((c) => (
          <li key={c.id} className="flex items-center gap-2 py-3">
            <button
              type="button"
              onClick={() => void elegir(c.id)}
              aria-pressed={c.id === elegida}
              className="flex min-w-0 flex-1 items-center gap-3"
            >
              <Avatar />
              <Resumen cuenta={c} />
              {c.id === elegida && <Icono nombre="check" className="text-primary-container" />}
            </button>
            <button
              type="button"
              onClick={() => void olvidar(c.id)}
              className="rounded-full p-2 text-on-surface-variant"
            >
              <Icono nombre="delete" />
              <span className="sr-only">{`Quitar la cuenta de ${c.nombre || 'cliente'} de este celular`}</span>
            </button>
          </li>
        ))}
      </ul>
      <button
        type="button"
        onClick={alAgregar}
        className="flex items-center gap-2 py-2 text-label-md text-secondary"
      >
        <Icono nombre="add" />
        Agregar otra tarjeta
      </button>
    </div>
  )
}
