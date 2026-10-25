import { useMutation, useQuery } from '@tanstack/react-query'
import { useId, useState, type FormEvent } from 'react'
import { iniciarLogin, obtenerTeclado } from '../../api/auth'
import type { LoginSalida, TipoDocumento } from '../../api/tipos'
import { Boton } from '../../componentes/ui/Boton'
import { Icono } from '../../componentes/ui/Icono'
import { Tarjeta } from '../../componentes/ui/Tarjeta'
import {
  claveCuentasRecordadas,
  cuentasRecordadas,
  type CuentaRecordada,
} from '../../lib/cuentasRecordadas'
import { referenciaCliente } from '../../lib/huella'
import { CuentaElegida } from './CuentasGuardadas'
import { CamposNuevos } from './CamposNuevos'
import { TecladoAleatorio } from './TecladoAleatorio'
import {
  erroresDe,
  esquemaCredenciales,
  mensajeDeIngreso,
  type ErroresCredenciales,
} from './validacion'

export interface Credenciales {
  tipo_documento: TipoDocumento
  documento: string
  numero_tarjeta: string
}

export interface Ingreso {
  login: LoginSalida
  ref: string
  credenciales: Credenciales
  // Recordar en este celular después de pasar el segundo factor.
  recordar: boolean
}

interface Props {
  aviso?: string | null
  alIngresar: (ingreso: Ingreso) => void
}

// Con una cuenta recordada solo se pide la clave (como el BCP); si no, el formulario completo.
export function PasoCredenciales({ aviso, alIngresar }: Props) {
  const guardadas = useQuery({
    queryKey: claveCuentasRecordadas,
    queryFn: () => cuentasRecordadas!.leer(),
    enabled: cuentasRecordadas !== null,
    staleTime: Infinity,
  })
  const [agregando, setAgregando] = useState(false)
  const cuentas = guardadas.data?.cuentas ?? []
  const elegida = cuentas.find((c) => c.id === guardadas.data?.seleccionada) ?? cuentas[0]
  const ingreso = useIngresoConTeclado(alIngresar)

  // Mientras se leen las cuentas guardadas (un instante) no se muestra el formulario equivocado.
  const leyendo = cuentasRecordadas !== null && guardadas.isPending

  return (
    <div className="flex flex-col gap-5">
      {aviso && (
        <output className="block rounded bg-primary-fixed px-4 py-3 text-body-md text-primary">
          {aviso}
        </output>
      )}
      {leyendo ? null : elegida && !agregando ? (
        <FormularioRecordada
          cuenta={elegida}
          ingreso={ingreso}
          alAgregar={() => setAgregando(true)}
        />
      ) : (
        <FormularioCompleto
          ingreso={ingreso}
          alUsarGuardada={cuentas.length ? () => setAgregando(false) : undefined}
        />
      )}
    </div>
  )
}

type IngresoConTeclado = ReturnType<typeof useIngresoConTeclado>

function useIngresoConTeclado(alIngresar: (ingreso: Ingreso) => void) {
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

  const enviar = async (credenciales: Credenciales, recordar: boolean) => {
    const datos = { ...credenciales, posiciones }
    const resultado = esquemaCredenciales.safeParse(datos)
    if (!resultado.success) return setErrores(erroresDe(resultado))
    setErrores({})
    const salida = await login
      .mutateAsync({ ...datos, id_teclado: teclado.data!.id_teclado })
      .catch(() => null)
    if (!salida) return
    const ref = await referenciaCliente(credenciales.tipo_documento, credenciales.documento)
    alIngresar({ login: salida, ref, credenciales, recordar })
  }

  return {
    teclado,
    posiciones,
    setPosiciones,
    errores,
    enviar,
    reintentarTeclado: () => setIntento((i) => i + 1),
    pendiente: login.isPending,
    error: login.error ? mensajeDeIngreso(login.error) : null,
  }
}

function FormularioRecordada({
  cuenta,
  ingreso,
  alAgregar,
}: {
  cuenta: CuentaRecordada
  ingreso: IngresoConTeclado
  alAgregar: () => void
}) {
  const enviar = (e: FormEvent) => {
    e.preventDefault()
    const { tipo_documento, documento, numero_tarjeta } = cuenta
    void ingreso.enviar({ tipo_documento, documento, numero_tarjeta }, false)
  }
  return (
    <form onSubmit={enviar} noValidate className="flex flex-col gap-5">
      <Tarjeta className="flex flex-col gap-4 p-5">
        <CuentaElegida cuenta={cuenta} alAgregar={alAgregar} />
        <ClaveYEnvio ingreso={ingreso} />
      </Tarjeta>
      <ErrorYBoton ingreso={ingreso} />
    </form>
  )
}

function FormularioCompleto({
  ingreso,
  alUsarGuardada,
}: {
  ingreso: IngresoConTeclado
  alUsarGuardada?: () => void
}) {
  const [tipo, setTipo] = useState<TipoDocumento>('DNI')
  const [documento, setDocumento] = useState('')
  const [tarjeta, setTarjeta] = useState('')
  // Desactivado por defecto (decisión del 25/10/2026): el cliente elige recordar.
  const [recordar, setRecordar] = useState(false)

  const enviar = (e: FormEvent) => {
    e.preventDefault()
    void ingreso.enviar(
      { tipo_documento: tipo, documento, numero_tarjeta: tarjeta },
      recordar && cuentasRecordadas !== null,
    )
  }

  return (
    <form onSubmit={enviar} noValidate className="flex flex-col gap-5">
      <Tarjeta className="flex flex-col gap-4 p-5">
        {alUsarGuardada && (
          <button
            type="button"
            onClick={alUsarGuardada}
            className="flex items-center gap-1 self-start text-label-md text-primary-container"
          >
            <Icono nombre="arrow_back" className="text-[18px]" />
            Usar una cuenta guardada
          </button>
        )}
        <CamposNuevos
          tipo={tipo}
          setTipo={setTipo}
          documento={documento}
          setDocumento={setDocumento}
          tarjeta={tarjeta}
          setTarjeta={setTarjeta}
          errores={ingreso.errores}
        />
        <ClaveYEnvio ingreso={ingreso} />
        {cuentasRecordadas && <InterruptorRecordar valor={recordar} alCambiar={setRecordar} />}
      </Tarjeta>
      <ErrorYBoton ingreso={ingreso} />
    </form>
  )
}

function InterruptorRecordar({
  valor,
  alCambiar,
}: {
  valor: boolean
  alCambiar: (v: boolean) => void
}) {
  const id = useId()
  return (
    <div className="flex items-center justify-between gap-3">
      <span className="flex flex-col">
        <label htmlFor={id} className="text-body-md text-tinta">
          Recordar en este celular
        </label>
        <span id={`${id}-ayuda`} className="text-body-sm text-on-surface-variant">
          La próxima vez solo pediremos tu clave. Se guarda cifrado en este celular.
        </span>
      </span>
      <span className="relative shrink-0">
        <input
          id={id}
          type="checkbox"
          role="switch"
          aria-checked={valor}
          aria-describedby={`${id}-ayuda`}
          checked={valor}
          onChange={(e) => alCambiar(e.target.checked)}
          className="peer absolute inset-0 z-10 cursor-pointer opacity-0"
        />
        <span
          aria-hidden
          className="block h-7 w-12 rounded-full bg-outline-variant transition peer-checked:bg-accion peer-focus-visible:ring-2 peer-focus-visible:ring-primary-container after:absolute after:top-1 after:left-1 after:size-5 after:rounded-full after:bg-white after:transition peer-checked:after:translate-x-5"
        />
      </span>
    </div>
  )
}

function ClaveYEnvio({ ingreso }: { ingreso: IngresoConTeclado }) {
  const { teclado, posiciones, setPosiciones } = ingreso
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
      {teclado.isPending && (
        <p className="py-8 text-center text-body-md">Preparando teclado seguro…</p>
      )}
      {teclado.isError && (
        <Boton variante="secundario" icono="refresh" onClick={ingreso.reintentarTeclado}>
          No se pudo cargar el teclado. Reintentar
        </Boton>
      )}
      {teclado.data && (
        <TecladoAleatorio
          digitos={teclado.data.digitos}
          cantidad={posiciones.length}
          alTocar={(p) => setPosiciones([...posiciones, p])}
          alBorrar={() => setPosiciones(posiciones.slice(0, -1))}
          alLimpiar={() => setPosiciones([])}
        />
      )}
      {ingreso.errores.posiciones && (
        <span className="text-body-sm text-critico">{ingreso.errores.posiciones}</span>
      )}
    </div>
  )
}

function ErrorYBoton({ ingreso }: { ingreso: IngresoConTeclado }) {
  return (
    <>
      {ingreso.error && (
        <p role="alert" className="rounded bg-error-container px-4 py-3 text-body-md text-critico">
          {ingreso.error}
        </p>
      )}
      <Boton type="submit" ancho cargando={ingreso.pendiente} disabled={!ingreso.teclado.data}>
        Iniciar sesión
        <Icono nombre="arrow_forward" />
      </Boton>
    </>
  )
}
