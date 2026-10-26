import { useEffect, useRef, type ClipboardEvent, type KeyboardEvent } from 'react'

// Código TOTP de 6 dígitos en celdas separadas, con salto automático de foco (DESIGN.md).

interface Props {
  valor: string
  alCambiar: (valor: string) => void
  alCompletar?: (valor: string) => void
  etiqueta: string
  longitud?: number
  error?: string | null
  deshabilitado?: boolean
}

export function EntradaCodigo({
  valor,
  alCambiar,
  alCompletar,
  etiqueta,
  longitud = 6,
  error,
  deshabilitado = false,
}: Props) {
  const celdas = useRef<(HTMLInputElement | null)[]>([])
  // El foco salta antes de que React vuelva a pintar con el valor nuevo: onFocus lee este.
  const ultimo = useRef(valor)
  useEffect(() => {
    ultimo.current = valor
  }, [valor])
  const digitos = Array.from({ length: longitud }, (_, i) => valor[i] ?? '')

  const enfocar = (i: number) => celdas.current[Math.max(0, Math.min(i, longitud - 1))]?.focus()

  const fijar = (nuevo: string) => {
    const limpio = nuevo.replace(/\D/g, '').slice(0, longitud)
    ultimo.current = limpio
    alCambiar(limpio)
    if (limpio.length === longitud) alCompletar?.(limpio)
    return limpio
  }

  const escribir = (i: number, texto: string) => {
    const digito = texto.replace(/\D/g, '').slice(-1)
    if (!digito) return
    // onFocus impide saltarse celdas, así que i nunca pasa de valor.length.
    fijar(valor.slice(0, i) + digito + valor.slice(i + 1))
    enfocar(i + 1)
  }

  const teclear = (i: number, e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== 'Backspace') return
    e.preventDefault()
    const objetivo = digitos[i] ? i : i - 1
    if (objetivo < 0) return
    fijar(valor.slice(0, objetivo))
    enfocar(objetivo)
  }

  const pegar = (e: ClipboardEvent<HTMLInputElement>) => {
    e.preventDefault()
    const limpio = fijar(e.clipboardData.getData('text'))
    enfocar(limpio.length)
  }

  return (
    <fieldset disabled={deshabilitado}>
      <legend className="mb-2 text-label-md text-on-surface-variant">{etiqueta}</legend>
      <div className="flex gap-2">
        {digitos.map((d, i) => (
          <input
            key={i}
            ref={(el) => {
              celdas.current[i] = el
            }}
            value={d}
            onChange={(e) => escribir(i, e.target.value)}
            onKeyDown={(e) => teclear(i, e)}
            onPaste={pegar}
            onFocus={() => i > ultimo.current.length && enfocar(ultimo.current.length)}
            inputMode="numeric"
            autoComplete={i === 0 ? 'one-time-code' : 'off'}
            maxLength={1}
            aria-label={`Dígito ${i + 1} de ${longitud}`}
            aria-invalid={error ? true : undefined}
            className={`h-13 w-full min-w-0 rounded border-2 bg-surface-container-low text-center font-mono text-headline-md text-primary outline-none focus:border-primary-container ${error ? 'border-critico' : 'border-outline-variant'}`}
          />
        ))}
      </div>
      {error && (
        <p role="alert" className="mt-2 text-body-sm text-critico">
          {error}
        </p>
      )}
    </fieldset>
  )
}
