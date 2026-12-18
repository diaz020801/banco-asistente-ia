import type { Dinero, Moneda } from '../../api/tipos'
import { formatearMonto, partesDelMonto, SIMBOLO } from '../../lib/dinero'

type Tamano = 'hero' | 'tarjeta' | 'linea'

interface Props {
  valor: Dinero
  moneda: Moneda
  tamano?: Tamano
  oculto?: boolean
  // Movimientos: "+S/ 350.00" o "-S/ 184.50".
  tipo?: 'cargo' | 'abono'
  className?: string
}

const TAMANOS: Record<Tamano, { numero: string; simbolo: string }> = {
  hero: { numero: 'text-monto-hero', simbolo: 'text-headline-md' },
  tarjeta: { numero: 'text-monto-tarjeta', simbolo: 'text-body-md font-bold' },
  linea: { numero: 'text-body-lg font-bold', simbolo: '' },
}

const COLOR_TIPO = { cargo: 'text-critico', abono: 'text-exito' }

export function Monto({
  valor,
  moneda,
  tamano = 'linea',
  oculto = false,
  tipo,
  className = '',
}: Props) {
  const estilos = TAMANOS[tamano]
  const color = tipo ? COLOR_TIPO[tipo] : ''
  const signo = tipo === 'cargo' ? '-' : tipo === 'abono' ? '+' : ''

  if (oculto) {
    return (
      <span className={`font-titulo tabular ${estilos.numero} ${className}`}>
        <span aria-hidden>{SIMBOLO[moneda]} ••••</span>
        <span className="sr-only">Saldo oculto</span>
      </span>
    )
  }

  const { signo: negativo, entero, decimales } = partesDelMonto(valor)
  return (
    // La parte visual se oculta al lector de pantalla, que lee el monto completo de una vez.
    <span className={`font-titulo tabular whitespace-nowrap ${color} ${className}`}>
      <span className={`${estilos.simbolo} mr-1`} aria-hidden>
        {signo}
        {negativo}
        {SIMBOLO[moneda]}
      </span>
      <span className={estilos.numero} aria-hidden>
        {entero}.{decimales}
      </span>
      <span className="sr-only">{`${signo}${formatearMonto(valor, moneda)}`}</span>
    </span>
  )
}
