import { useState } from 'react'
import { Boton } from '../componentes/ui/Boton'
import { Chip } from '../componentes/ui/Chip'
import { EntradaCodigo } from '../componentes/ui/EntradaCodigo'
import { HojaInferior } from '../componentes/ui/HojaInferior'
import { Monto } from '../componentes/ui/Monto'
import { Tarjeta } from '../componentes/ui/Tarjeta'

// Catálogo de los componentes base para revisarlos contra el DESIGN.md (solo en desarrollo).
export function Catalogo() {
  const [codigo, setCodigo] = useState('')
  const [hoja, setHoja] = useState(false)
  const [oculto, setOculto] = useState(false)

  return (
    <main className="mx-auto flex max-w-md flex-col gap-6 px-margen py-6">
      <h1 className="font-titulo text-headline-lg text-primary">Catálogo</h1>

      <section className="flex flex-col gap-3">
        <h2 className="font-titulo text-headline-sm text-primary">Botones</h2>
        <Boton icono="arrow_forward" ancho>
          Iniciar sesión
        </Boton>
        <Boton variante="secundario" icono="send">
          Transferir
        </Boton>
        <Boton cargando ancho>
          Cargando
        </Boton>
        <Boton variante="peligro" icono="credit_card_off" ancho>
          Bloquear tarjeta
        </Boton>
      </section>

      <section className="flex flex-wrap gap-2">
        <h2 className="w-full font-titulo text-headline-sm text-primary">Chips</h2>
        <Chip tono="mascara" icono="shield">
          [CCI_1]
        </Chip>
        <Chip tono="exito">● TLS 1.3</Chip>
        <Chip tono="critico">Sesión 0:45</Chip>
        <Chip tono="biometria" icono="fingerprint">
          Huella
        </Chip>
        <Chip>Principal</Chip>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="font-titulo text-headline-sm text-primary">Montos</h2>
        <Tarjeta className="flex flex-col gap-2">
          <Monto valor="4850.20" moneda="PEN" tamano="hero" oculto={oculto} />
          <Monto valor="1240" moneda="USD" tamano="tarjeta" oculto={oculto} />
          <Monto valor="184.50" moneda="PEN" tipo="cargo" />
          <Monto valor="350" moneda="PEN" tipo="abono" />
          <Boton variante="fantasma" icono="visibility" onClick={() => setOculto(!oculto)}>
            {oculto ? 'Mostrar saldos' : 'Ocultar saldos'}
          </Boton>
        </Tarjeta>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="font-titulo text-headline-sm text-primary">Código TOTP</h2>
        <EntradaCodigo etiqueta="Código de 6 dígitos" valor={codigo} alCambiar={setCodigo} />
        <Boton variante="secundario" onClick={() => setHoja(true)}>
          Abrir hoja inferior
        </Boton>
      </section>

      <HojaInferior abierta={hoja} titulo="Confirmar operación" alCerrar={() => setHoja(false)}>
        <p className="text-body-md">Contenido de la hoja.</p>
      </HojaInferior>
    </main>
  )
}
