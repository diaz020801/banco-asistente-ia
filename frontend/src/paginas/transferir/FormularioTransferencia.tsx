import { useQuery } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { ErrorApi } from '../../api/errores'
import { consultarTitular } from '../../api/operaciones'
import type { Cuenta, DatosTransferencia } from '../../api/tipos'
import { Boton } from '../../componentes/ui/Boton'
import { Icono } from '../../componentes/ui/Icono'
import { Monto } from '../../componentes/ui/Monto'
import { Tarjeta } from '../../componentes/ui/Tarjeta'
import { SIMBOLO } from '../../lib/dinero'
import {
  datosDe,
  formatearCuentaDestino,
  PATRON_DESTINO,
  validar,
  type ErroresTransferencia,
  type Formulario,
  type TipoDestino,
} from './validacion'

interface Props {
  cuentas: Cuenta[]
  formulario: Formulario
  alCambiar: (f: Formulario) => void
  alContinuar: (datos: DatosTransferencia, origen: Cuenta, titular: string | null) => void
  // Con un QR el destino ya está lleno: solo falta el monto.
  enfocarMonto?: boolean
}

const CAMPO =
  'h-13 w-full rounded border-2 border-transparent bg-surface-container-low px-4 font-mono text-body-lg text-primary outline-none focus:border-primary-container aria-invalid:border-critico'

export function FormularioTransferencia({
  cuentas,
  formulario: f,
  alCambiar,
  alContinuar,
  enfocarMonto,
}: Props) {
  const [errores, setErrores] = useState<ErroresTransferencia>({})
  const idMonto = useId()
  const campoMonto = useEnfoque<HTMLInputElement>(Boolean(enfocarMonto))
  const origen = cuentas.find((c) => c.id_cuenta === f.idOrigen)
  const cambiar = (parcial: Partial<Formulario>) => alCambiar({ ...f, ...parcial })
  const titular = useTitular(f)

  const enviar = (e: FormEvent) => {
    e.preventDefault()
    const encontrados = validar(f, cuentas)
    if (titular.noExiste) encontrados.destino ??= 'No encontramos una cuenta con ese CCI'
    setErrores(encontrados)
    if (Object.keys(encontrados).length === 0 && origen) {
      alContinuar(datosDe(f, origen), origen, titular.nombre)
    }
  }

  return (
    <form onSubmit={enviar} noValidate className="flex flex-col gap-5">
      <Tarjeta className="flex flex-col gap-4 p-5">
        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-label-md text-on-surface-variant">Desde</legend>
          {cuentas.map((c) => (
            <label
              key={c.id_cuenta}
              className="flex cursor-pointer items-center gap-3 rounded-md border-2 border-divisor p-3 has-checked:border-primary-container has-checked:bg-primary-fixed/40"
            >
              <input
                type="radio"
                name="origen"
                value={c.id_cuenta}
                checked={f.idOrigen === c.id_cuenta}
                onChange={() => cambiar({ idOrigen: c.id_cuenta })}
                className="accent-primary-container"
              />
              <span className="flex flex-1 flex-col">
                <span className="text-body-md font-semibold text-primary">{c.nombre}</span>
                <span className="font-mono text-telemetria text-on-surface-variant">
                  {c.numero}
                </span>
              </span>
              <Monto valor={c.saldo} moneda={c.moneda} />
            </label>
          ))}
          {errores.origen && <TextoError>{errores.origen}</TextoError>}
        </fieldset>

        <fieldset className="flex flex-col gap-2">
          <legend className="mb-2 text-label-md text-on-surface-variant">Hacia</legend>
          <SelectorDestino
            valor={f.tipoDestino}
            alCambiar={(tipoDestino) => cambiar({ tipoDestino, destino: '' })}
          />
          <label className="flex flex-col gap-2">
            <span className="sr-only">
              {f.tipoDestino === 'cci' ? 'CCI de destino' : 'Número de cuenta de destino'}
            </span>
            <input
              className={CAMPO}
              inputMode="numeric"
              autoComplete="off"
              placeholder={f.tipoDestino === 'cci' ? '20 dígitos' : '193-12345678-0-12'}
              value={f.destino}
              aria-invalid={errores.destino ? true : undefined}
              onChange={(e) =>
                cambiar({
                  destino:
                    f.tipoDestino === 'cci'
                      ? e.target.value.replace(/\D/g, '').slice(0, 20)
                      : formatearCuentaDestino(e.target.value),
                })
              }
            />
          </label>
          <EstadoTitular titular={titular} tipo={f.tipoDestino} />
          {errores.destino && <TextoError>{errores.destino}</TextoError>}
        </fieldset>

        <div className="flex flex-col gap-2">
          <label htmlFor={idMonto} className="text-label-md text-on-surface-variant">
            Monto
          </label>
          <span className="flex items-center gap-2 rounded border-2 border-transparent bg-surface-container-low px-4 focus-within:border-primary-container">
            <span className="font-titulo text-headline-md text-primary" aria-hidden>
              {origen ? SIMBOLO[origen.moneda] : 'S/'}
            </span>
            <input
              ref={campoMonto}
              id={idMonto}
              aria-describedby={errores.monto ? `${idMonto}-error` : undefined}
              className="h-14 w-full bg-transparent font-titulo text-headline-md text-primary tabular outline-none"
              inputMode="decimal"
              autoComplete="off"
              placeholder="0.00"
              value={f.monto}
              aria-invalid={errores.monto ? true : undefined}
              onChange={(e) =>
                cambiar({ monto: e.target.value.replace(',', '.').replace(/[^\d.]/g, '') })
              }
            />
          </span>
          {errores.monto && <TextoError id={`${idMonto}-error`}>{errores.monto}</TextoError>}
        </div>
      </Tarjeta>
      <Boton type="submit" ancho icono="arrow_forward">
        Continuar
      </Boton>
    </form>
  )
}

function useEnfoque<T extends HTMLElement>(enfocar: boolean) {
  const ref = useRef<T>(null)
  useEffect(() => {
    if (enfocar) ref.current?.focus()
  }, [enfocar])
  return ref
}

function TextoError({ children, id }: { children: ReactNode; id?: string }) {
  return (
    <span id={id} className="text-body-sm text-critico">
      {children}
    </span>
  )
}

function SelectorDestino({
  valor,
  alCambiar,
}: {
  valor: TipoDestino
  alCambiar: (t: TipoDestino) => void
}) {
  const opciones: { valor: TipoDestino; etiqueta: string }[] = [
    { valor: 'cci', etiqueta: 'CCI' },
    { valor: 'cuenta', etiqueta: 'N.° de cuenta' },
  ]
  return (
    <div className="grid grid-cols-2 gap-1 rounded-md bg-surface-container p-1">
      {opciones.map((o) => (
        <label
          key={o.valor}
          className="flex h-10 cursor-pointer items-center justify-center rounded text-label-md text-on-surface-variant has-checked:bg-surface-container-lowest has-checked:text-primary has-checked:shadow-nivel1"
        >
          <input
            type="radio"
            name="tipo_destino"
            checked={valor === o.valor}
            onChange={() => alCambiar(o.valor)}
            className="sr-only"
          />
          {o.etiqueta}
        </label>
      ))}
    </div>
  )
}

interface EstadoDeTitular {
  nombre: string | null
  buscando: boolean
  noExiste: boolean
  fallo: boolean
}

// Con un CCI completo se consulta el titular (nombre parcialmente oculto) para confirmar a quién
// se envía. Con número de cuenta el backend no ofrece la consulta: el titular sale al terminar.
function useTitular(f: Formulario): EstadoDeTitular {
  const activo = f.tipoDestino === 'cci' && PATRON_DESTINO.cci.test(f.destino)
  const consulta = useQuery({
    queryKey: ['titular', f.destino],
    queryFn: () => consultarTitular(f.destino),
    enabled: activo,
    staleTime: 60_000,
  })
  const noExiste = consulta.error instanceof ErrorApi && consulta.error.status === 404
  return {
    nombre: activo ? (consulta.data?.titular ?? null) : null,
    buscando: activo && consulta.isFetching,
    noExiste: activo && noExiste,
    fallo: activo && consulta.isError && !noExiste,
  }
}

function EstadoTitular({ titular, tipo }: { titular: EstadoDeTitular; tipo: TipoDestino }) {
  if (tipo === 'cuenta') return null
  if (titular.buscando) {
    return <span className="text-body-sm text-on-surface-variant">Buscando al titular…</span>
  }
  if (titular.noExiste) {
    return <TextoError>No encontramos una cuenta con ese CCI</TextoError>
  }
  if (titular.fallo) {
    return <TextoError>No se pudo consultar el titular. Revisa tu conexión.</TextoError>
  }
  if (!titular.nombre) return null
  return (
    <output className="flex items-center gap-2 rounded bg-exito/10 px-3 py-2 text-body-md text-exito">
      <Icono nombre="verified" className="text-[18px]" />
      Titular: <strong>{titular.nombre}</strong>
    </output>
  )
}
