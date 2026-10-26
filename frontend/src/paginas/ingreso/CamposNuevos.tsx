import type { ReactElement } from 'react'
import type { TipoDocumento } from '../../api/tipos'
import { agruparTarjeta, type ErroresCredenciales } from './validacion'

const TIPOS: { valor: TipoDocumento; etiqueta: string }[] = [
  { valor: 'DNI', etiqueta: 'DNI' },
  { valor: 'CE', etiqueta: 'C.E.' },
  { valor: 'RUC', etiqueta: 'RUC' },
]

const CAMPO =
  'h-13 w-full rounded bg-surface-container-low px-4 font-mono text-body-lg text-primary outline-none border-2 border-transparent focus:border-primary-container aria-invalid:border-critico'

interface Props {
  tipo: TipoDocumento
  setTipo: (t: TipoDocumento) => void
  documento: string
  setDocumento: (d: string) => void
  tarjeta: string
  setTarjeta: (t: string) => void
  errores: ErroresCredenciales
}

// Documento y tarjeta para un ingreso con una cuenta que no está recordada en el celular.
export function CamposNuevos(p: Props) {
  return (
    <>
      <fieldset>
        <legend className="mb-2 text-label-md text-on-surface-variant">
          Documento de identidad
        </legend>
        <div className="grid grid-cols-3 gap-1 rounded-md bg-surface-container p-1">
          {TIPOS.map((t) => (
            <label
              key={t.valor}
              className="flex h-10 cursor-pointer items-center justify-center rounded text-label-md text-on-surface-variant has-checked:bg-surface-container-lowest has-checked:text-primary has-checked:shadow-nivel1"
            >
              <input
                type="radio"
                name="tipo_documento"
                value={t.valor}
                checked={p.tipo === t.valor}
                onChange={() => p.setTipo(t.valor)}
                className="sr-only"
              />
              {t.etiqueta}
            </label>
          ))}
        </div>
      </fieldset>
      <Campo etiqueta="Número de documento" error={p.errores.documento}>
        <input
          className={CAMPO}
          inputMode="numeric"
          autoComplete="off"
          value={p.documento}
          maxLength={12}
          aria-invalid={p.errores.documento ? true : undefined}
          onChange={(e) => p.setDocumento(e.target.value.replace(/\D/g, ''))}
        />
      </Campo>
      <Campo etiqueta="N.° de tarjeta de débito" error={p.errores.numero_tarjeta}>
        <input
          className={CAMPO}
          inputMode="numeric"
          autoComplete="off"
          value={agruparTarjeta(p.tarjeta)}
          maxLength={23}
          aria-invalid={p.errores.numero_tarjeta ? true : undefined}
          onChange={(e) => p.setTarjeta(e.target.value.replace(/\D/g, '').slice(0, 19))}
        />
      </Campo>
    </>
  )
}

function Campo({
  etiqueta,
  error,
  children,
}: {
  etiqueta: string
  error?: string
  children: ReactElement
}) {
  return (
    <label className="flex flex-col gap-2">
      <span className="text-label-md text-on-surface-variant">{etiqueta}</span>
      {children}
      {error && <span className="text-body-sm text-critico">{error}</span>}
    </label>
  )
}
