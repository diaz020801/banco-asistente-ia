import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { claves, obtenerPosicion } from '../../api/banco'
import { ErrorApi } from '../../api/errores'
import { transferir } from '../../api/operaciones'
import type { Cuenta, DatosTransferencia, PruebaMfa, TransferenciaSalida } from '../../api/tipos'
import { ErrorCarga, Esqueleto } from '../../componentes/EstadoCarga'
import { HojaConfirmacion } from '../../componentes/HojaConfirmacion'
import { Plantilla } from '../../componentes/Plantilla'
import { FormularioTransferencia } from './FormularioTransferencia'
import { ResultadoTransferencia, ResumenTransferencia } from './Resumen'
import type { Formulario } from './validacion'

export type Resultado =
  | { tipo: 'hecha'; transferencia: TransferenciaSalida }
  // 409: esa clave de idempotencia ya se procesó. Se muestra como hecha, sin cobrar otra vez.
  | { tipo: 'ya_procesada'; id_transferencia: string }

interface Intento {
  datos: DatosTransferencia
  origen: Cuenta
  titular: string | null
  clave: string
}

const mismosDatos = (a: DatosTransferencia, b: DatosTransferencia) =>
  JSON.stringify(a) === JSON.stringify(b)

// Transferencia con step-up e idempotencia (sección 4 de docs/guia_frontend.md, F-05).
export function Transferir() {
  const [parametros] = useSearchParams()
  const consultas = useQueryClient()
  const posicion = useQuery({ queryKey: claves.posicion, queryFn: obtenerPosicion })
  const [formulario, setFormulario] = useState<Formulario>({
    idOrigen: parametros.get('origen') ?? '',
    tipoDestino: 'cci',
    destino: '',
    monto: '',
  })
  const [intento, setIntento] = useState<Intento | null>(null)
  const [confirmando, setConfirmando] = useState(false)
  const [resultado, setResultado] = useState<Resultado | null>(null)

  // La clave se crea una vez por intención; si los datos no cambiaron (reintento tras un corte)
  // se reutiliza la misma, y el backend no cobra dos veces.
  const continuar = (datos: DatosTransferencia, origen: Cuenta, titular: string | null) => {
    const clave = intento && mismosDatos(intento.datos, datos) ? intento.clave : crypto.randomUUID()
    setIntento({ datos, origen, titular, clave })
    setConfirmando(true)
  }

  const ejecutar = async (prueba: PruebaMfa): Promise<Resultado> => {
    try {
      const transferencia = await transferir(intento!.datos, prueba, intento!.clave)
      return { tipo: 'hecha', transferencia }
    } catch (error) {
      const id = error instanceof ErrorApi && error.status === 409 && error.cuerpo.id_transferencia
      if (typeof id === 'string') return { tipo: 'ya_procesada', id_transferencia: id }
      throw error
    }
  }

  const terminar = (r: Resultado) => {
    setConfirmando(false)
    setResultado(r)
    void consultas.invalidateQueries({ queryKey: claves.posicion })
    void consultas.invalidateQueries({ queryKey: ['movimientos'] })
  }

  return (
    <Plantilla titulo="Transferir" volverA="/operaciones">
      <h1 className="font-titulo text-headline-lg text-primary">Transferir</h1>
      {resultado && intento ? (
        <ResultadoTransferencia resultado={resultado} origen={intento.origen} />
      ) : posicion.isPending ? (
        <Esqueleto alto="h-64" />
      ) : posicion.isError ? (
        <ErrorCarga error={posicion.error} reintentar={() => posicion.refetch()} />
      ) : (
        <FormularioTransferencia
          cuentas={posicion.data.cuentas}
          formulario={formulario}
          alCambiar={setFormulario}
          alContinuar={continuar}
        />
      )}
      {intento && (
        <HojaConfirmacion
          abierta={confirmando}
          titulo="Confirmar transferencia"
          operacion={{ tipo: 'transferencia', ...intento.datos }}
          motivo="Autorizar la transferencia"
          textoConfirmar="Confirmar transferencia"
          ejecutar={ejecutar}
          alTerminar={terminar}
          alCerrar={() => setConfirmando(false)}
        >
          <ResumenTransferencia
            datos={intento.datos}
            origen={intento.origen}
            titular={intento.titular}
            clave={intento.clave}
          />
        </HojaConfirmacion>
      )}
    </Plantilla>
  )
}
