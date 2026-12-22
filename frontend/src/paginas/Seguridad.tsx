import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { registrarDispositivo } from '../api/auth'
import { mensajeParaCliente } from '../api/errores'
import { sesion } from '../api/sesion'
import { Plantilla } from '../componentes/Plantilla'
import { Boton } from '../componentes/ui/Boton'
import { Chip } from '../componentes/ui/Chip'
import { EntradaCodigo } from '../componentes/ui/EntradaCodigo'
import { Icono } from '../componentes/ui/Icono'
import { Tarjeta } from '../componentes/ui/Tarjeta'
import { NOMBRE_VERSION_APP } from '../lib/actualizacion'
import { dispositivos, ErrorHuella, obtenerHuella, type Huella } from '../lib/huella'
import { salir } from '../sesion/ganchos'

// Registro del celular para entrar y confirmar operaciones con la huella (RNF-03).
export function Seguridad() {
  const ref = sesion.referencia()
  return (
    <Plantilla titulo="Seguridad">
      <h1 className="pt-2 font-titulo text-headline-lg text-primary">Seguridad</h1>
      {ref && <SeccionHuella refCliente={ref} />}
      <Tarjeta className="flex flex-col gap-3">
        <h2 className="font-titulo text-headline-sm text-primary">Sesión</h2>
        <p className="text-body-md text-on-surface-variant">
          Tu sesión se cierra sola tras 5 minutos sin actividad y dura como máximo 15 minutos.
        </p>
        <Boton variante="secundario" icono="logout" onClick={() => salir('salida')}>
          Cerrar sesión
        </Boton>
      </Tarjeta>
      <Link
        to="/asesor"
        className="flex items-center justify-center gap-1.5 py-2 text-label-md text-on-surface-variant underline"
      >
        <Icono nombre="support_agent" className="text-[18px]" />
        Panel del asesor (personal del banco)
      </Link>
      <p className="text-center text-label-md text-on-surface-variant">
        Versión de la app: {NOMBRE_VERSION_APP}
      </p>
    </Plantilla>
  )
}

function SeccionHuella({ refCliente }: { refCliente: string }) {
  const huella = obtenerHuella()
  const disponible = useQuery({
    queryKey: ['huella-disponible'],
    queryFn: () => huella?.disponible() ?? Promise.resolve(false),
    staleTime: Infinity,
  })
  const [registrado, setRegistrado] = useState(() => dispositivos.obtener(refCliente))

  const desactivar = () => {
    dispositivos.olvidar(refCliente)
    void huella?.borrarClave(refCliente)
    setRegistrado(null)
  }

  return (
    <Tarjeta className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2 className="flex items-center gap-2 font-titulo text-headline-sm text-primary">
          <Icono nombre="fingerprint" className="text-biometria" />
          Huella en este celular
        </h2>
        {registrado && (
          <Chip tono="exito" icono="check">
            Activa
          </Chip>
        )}
      </div>
      {!huella || disponible.data === false ? (
        <p className="text-body-md text-on-surface-variant">
          Este dispositivo no tiene huella disponible. Usa tu código TOTP para entrar y confirmar
          operaciones.
        </p>
      ) : registrado ? (
        <>
          <p className="text-body-md text-on-surface-variant">
            Puedes entrar y autorizar transferencias o bloqueos con tu huella.
          </p>
          <Boton variante="secundario" icono="block" onClick={desactivar}>
            Desactivar en este celular
          </Boton>
        </>
      ) : (
        <FormularioActivar huella={huella} refCliente={refCliente} alActivar={setRegistrado} />
      )}
    </Tarjeta>
  )
}

function FormularioActivar({
  huella,
  refCliente,
  alActivar,
}: {
  huella: Huella
  refCliente: string
  alActivar: (idDispositivo: string) => void
}) {
  const [nombre, setNombre] = useState('Mi celular')
  const [codigo, setCodigo] = useState('')
  const activar = useMutation({
    mutationFn: async () => {
      const dispositivo = await registrarDispositivo({ nombre: nombre.trim(), codigo_totp: codigo })
      // La clave se muestra una sola vez: va directo al Keystore protegido por la huella.
      await huella.guardarClave(refCliente, dispositivo.clave_dispositivo_b64)
      dispositivos.guardar(refCliente, dispositivo.id_dispositivo)
      return dispositivo.id_dispositivo
    },
    onSuccess: alActivar,
    onError: () => setCodigo(''),
  })

  const error = activar.error
    ? activar.error instanceof ErrorHuella
      ? 'No se pudo guardar la clave con tu huella. Inténtalo otra vez.'
      : mensajeParaCliente(activar.error)
    : null

  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(e) => {
        e.preventDefault()
        activar.mutate()
      }}
    >
      <p className="text-body-md text-on-surface-variant">
        Para activarla confirma con el código de tu app autenticadora.
        {huella.tipo === 'simulada' && ' (En el navegador la huella se simula: solo desarrollo.)'}
      </p>
      <label className="flex flex-col gap-2">
        <span className="text-label-md text-on-surface-variant">Nombre del dispositivo</span>
        <input
          className="h-12 rounded border-2 border-transparent bg-surface-container-low px-4 text-body-lg text-primary outline-none focus:border-primary-container"
          value={nombre}
          maxLength={100}
          onChange={(e) => setNombre(e.target.value)}
        />
      </label>
      <EntradaCodigo
        etiqueta="Código TOTP"
        valor={codigo}
        alCambiar={setCodigo}
        error={error}
        deshabilitado={activar.isPending}
      />
      <Boton
        type="submit"
        icono="fingerprint"
        cargando={activar.isPending}
        disabled={codigo.length !== 6 || !nombre.trim()}
      >
        Activar huella
      </Boton>
    </form>
  )
}
