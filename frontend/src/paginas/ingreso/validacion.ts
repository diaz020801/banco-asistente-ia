import { z } from 'zod'
import { ErrorApi, mensajeParaCliente } from '../../api/errores'
import type { TipoDocumento } from '../../api/tipos'

// El backend acepta 8-12 dígitos para cualquier documento; la app pide el formato real.
export const FORMATO_DOCUMENTO: Record<TipoDocumento, { patron: RegExp; ayuda: string }> = {
  DNI: { patron: /^\d{8}$/, ayuda: 'El DNI tiene 8 dígitos' },
  CE: { patron: /^\d{9,12}$/, ayuda: 'El carné de extranjería tiene de 9 a 12 dígitos' },
  RUC: { patron: /^\d{11}$/, ayuda: 'El RUC tiene 11 dígitos' },
}

export const esquemaCredenciales = z
  .object({
    tipo_documento: z.enum(['DNI', 'CE', 'RUC']),
    documento: z.string(),
    numero_tarjeta: z.string().regex(/^\d{13,19}$/, 'La tarjeta tiene de 13 a 19 dígitos'),
    posiciones: z.array(z.number().int().min(0).max(9)).length(6, 'Ingresa tu clave de 6 dígitos'),
  })
  .refine((d) => FORMATO_DOCUMENTO[d.tipo_documento].patron.test(d.documento), {
    path: ['documento'],
    error: (problema) =>
      FORMATO_DOCUMENTO[(problema.input as { tipo_documento: TipoDocumento }).tipo_documento].ayuda,
  })

export type ErroresCredenciales = Partial<
  Record<'documento' | 'numero_tarjeta' | 'posiciones', string>
>

export function erroresDe(resultado: z.ZodSafeParseError<unknown>): ErroresCredenciales {
  const errores: ErroresCredenciales = {}
  for (const problema of resultado.error.issues) {
    const campo = problema.path[0] as keyof ErroresCredenciales
    errores[campo] ??= problema.message
  }
  return errores
}

// "4557891234567890" → "4557 8912 3456 7890"
export const agruparTarjeta = (digitos: string) => digitos.replace(/(\d{4})(?=\d)/g, '$1 ')

// En el ingreso, 401 y 403 traen un detail pensado para el cliente (clave errada, código
// incorrecto, cuenta bloqueada hasta tal hora).
export function mensajeDeIngreso(error: unknown): string {
  if (error instanceof ErrorApi && [401, 403].includes(error.status)) {
    return typeof error.detalle === 'string' ? error.detalle : 'Los datos no son correctos.'
  }
  return mensajeParaCliente(error)
}
