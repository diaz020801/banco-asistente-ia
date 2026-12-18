// Fechas en hora de Lima (el backend guarda TIMESTAMPTZ en UTC).

const ZONA = 'America/Lima'
const dia = new Intl.DateTimeFormat('en-CA', { timeZone: ZONA, dateStyle: 'short' })
const hora = new Intl.DateTimeFormat('es-PE', {
  timeZone: ZONA,
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})
const diaMes = new Intl.DateTimeFormat('es-PE', { timeZone: ZONA, day: 'numeric', month: 'short' })

const DIA_MS = 86_400_000

// "Hoy 14:20", "Ayer 19:40", "16 oct. 10:05"
export function formatearFechaMovimiento(iso: string, ahora: Date = new Date()): string {
  const fecha = new Date(iso)
  const hhmm = hora.format(fecha)
  const diaFecha = dia.format(fecha)
  if (diaFecha === dia.format(ahora)) return `Hoy ${hhmm}`
  if (diaFecha === dia.format(new Date(ahora.getTime() - DIA_MS))) return `Ayer ${hhmm}`
  return `${diaMes.format(fecha)} ${hhmm}`
}
