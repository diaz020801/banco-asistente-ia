import { useMutation, useQuery } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactElement } from 'react'
import { iniciarLogin, obtenerTeclado } from '../../api/auth'
import type { LoginSalida, TipoDocumento } from '../../api/tipos'
import { Boton } from '../../componentes/ui/Boton'
import { Icono } from '../../componentes/ui/Icono'
import { Tarjeta } from '../../componentes/ui/Tarjeta'
import { referenciaCliente } from '../../lib/huella'
import { TecladoAleatorio } from './TecladoAleatorio'
import {
  agruparTarjeta,
  erroresDe,
  esquemaCredenciales,
  mensajeDeIngreso,
  type ErroresCredenciales,
} from './validacion'

interface Props {
  aviso?: string | null
  alIngresar: (login: LoginSalida, ref: string) => void
}

const TIPOS: { valor: TipoDocumento; etiqueta: string }[] = [
  { valor: 'DNI', etiqueta: 'DNI' },
  { valor: 'CE', etiqueta: 'C.E.' },
  { valor: 'RUC', etiqueta: 'RUC' },
]

const CAMPO =
  'h-13 w-full rounded bg-surface-container-low px-4 font-mono text-body-lg text-primary outline-none border-2 border-transparent focus:border-primary-container aria-invalid:border-critico'

export function PasoCredenciales({ aviso, alIngresar }: Props) {
  const [tipo, setTipo] = useState<TipoDocumento>('DNI')
  const [documento, setDocumento] = useState('')
  const [tarjeta, setTarjeta] = useState('')
  const [posiciones, setPosiciones] = useState<number[]>([])
  const [errores, setErrores] = useState<ErroresCredenciales>({})
  // Cada teclado sirve una sola vez: un intento nuevo pide otro.
  const [intento, setIntento] = useState(0)

  const teclado = useQuery({
    queryKey: ['teclado', intento],
    queryFn: obtenerTeclado,
    staleTime: Infinity,
    gcTime: 0,
  })

  const login = useMutation({
    mutationFn: iniciarLogin,
    onSettled: () => {
      setPosiciones([])
      setIntento((i) => i + 1)
    },
  })

  const enviar = async (e: FormEvent) => {
    e.preventDefault()
    const datos = { tipo_documento: tipo, documento, numero_tarjeta: tarjeta, posiciones }
    const resultado = esquemaCredenciales.safeParse(datos)
    if (!resultado.success) return setErrores(erroresDe(resultado))
    setErrores({})
    const salida = await login
      .mutateAsync({ ...datos, id_teclado: teclado.data!.id_teclado })
      .catch(() => null)
    if (salida) alIngresar(salida, await referenciaCliente(tipo, documento))
  }

  const error = login.error ? mensajeDeIngreso(login.error) : null

  return (
    <form onSubmit={enviar} noValidate className="flex flex-col gap-5">
      {aviso && (
        <output className="block rounded bg-primary-fixed px-4 py-3 text-body-md text-primary">
          {aviso}
        </output>
      )}
      <Tarjeta className="flex flex-col gap-4 p-5">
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
                  checked={tipo === t.valor}
                  onChange={() => setTipo(t.valor)}
                  className="sr-only"
                />
                {t.etiqueta}
              </label>
            ))}
          </div>
        </fieldset>
        <Campo etiqueta="Número de documento" error={errores.documento}>
          <input
            className={CAMPO}
            inputMode="numeric"
            autoComplete="off"
            value={documento}
            maxLength={12}
            aria-invalid={errores.documento ? true : undefined}
            onChange={(e) => setDocumento(e.target.value.replace(/\D/g, ''))}
          />
        </Campo>
        <Campo etiqueta="N.° de tarjeta de débito" error={errores.numero_tarjeta}>
          <input
            className={CAMPO}
            inputMode="numeric"
            autoComplete="off"
            value={agruparTarjeta(tarjeta)}
            maxLength={23}
            aria-invalid={errores.numero_tarjeta ? true : undefined}
            onChange={(e) => setTarjeta(e.target.value.replace(/\D/g, '').slice(0, 19))}
          />
        </Campo>
        <ClaveConTeclado
          teclado={teclado.data?.digitos}
          cargando={teclado.isPending}
          fallo={teclado.isError}
          posiciones={posiciones}
          setPosiciones={setPosiciones}
          error={errores.posiciones}
          reintentar={() => setIntento((i) => i + 1)}
        />
      </Tarjeta>
      {error && (
        <p role="alert" className="rounded bg-error-container px-4 py-3 text-body-md text-critico">
          {error}
        </p>
      )}
      <Boton type="submit" ancho cargando={login.isPending} disabled={!teclado.data}>
        Iniciar sesión
        <Icono nombre="arrow_forward" />
      </Boton>
    </form>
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

interface PropsClave {
  teclado?: number[]
  cargando: boolean
  fallo: boolean
  posiciones: number[]
  setPosiciones: (p: number[]) => void
  error?: string
  reintentar: () => void
}

function ClaveConTeclado({
  teclado,
  cargando,
  fallo,
  posiciones,
  setPosiciones,
  error,
  reintentar,
}: PropsClave) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between">
        <span className="text-label-md text-on-surface-variant">
          Clave de internet de 6 dígitos
        </span>
        <span className="flex items-center gap-1 font-mono text-telemetria text-on-surface-variant">
          <Icono nombre="shuffle" className="text-[14px]" />
          Teclado aleatorio
        </span>
      </div>
      {cargando && <p className="py-8 text-center text-body-md">Preparando teclado seguro…</p>}
      {fallo && (
        <Boton variante="secundario" icono="refresh" onClick={reintentar}>
          No se pudo cargar el teclado. Reintentar
        </Boton>
      )}
      {teclado && (
        <TecladoAleatorio
          digitos={teclado}
          cantidad={posiciones.length}
          alTocar={(p) => setPosiciones([...posiciones, p])}
          alBorrar={() => setPosiciones(posiciones.slice(0, -1))}
          alLimpiar={() => setPosiciones([])}
        />
      )}
      {error && <span className="text-body-sm text-critico">{error}</span>}
    </div>
  )
}
