import QRCode from 'qrcode'
import { useEffect, useState } from 'react'
import type { Cuenta } from '../api/tipos'
import { SIMBOLO } from '../lib/dinero'
import { formatearCci } from '../lib/formato'
import { contenidoQr } from '../lib/qr'
import { HojaInferior } from './ui/HojaInferior'
import { Icono } from './ui/Icono'

// "Mi QR" de una cuenta, para cobrar al estilo Yape: quien lo escanea con la app ve el titular,
// digita el monto y confirma con huella o TOTP. El QR solo lleva el CCI y la moneda.
export function BotonMiQr({ cuenta }: { cuenta: Cuenta }) {
  const [abierta, setAbierta] = useState(false)
  return (
    <>
      <button
        type="button"
        onClick={() => setAbierta(true)}
        className="rounded-full p-2 text-primary"
      >
        <Icono nombre="qr_code_2" className="text-[18px]" />
        <span className="sr-only">Mostrar mi QR para cobrar</span>
      </button>
      {abierta && <HojaMiQr cuenta={cuenta} alCerrar={() => setAbierta(false)} />}
    </>
  )
}

function HojaMiQr({ cuenta, alCerrar }: { cuenta: Cuenta; alCerrar: () => void }) {
  const svg = useSvgQr(contenidoQr({ cci: cuenta.cci, moneda: cuenta.moneda }))
  return (
    <HojaInferior abierta titulo="Mi QR para cobrar" alCerrar={alCerrar}>
      <div className="flex flex-col items-center gap-3 text-center">
        {svg ? (
          <img
            src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`}
            alt={`Código QR de tu ${cuenta.nombre}`}
            className="size-60 rounded-md bg-white p-2 shadow-nivel1"
          />
        ) : (
          <span className="size-60 animate-pulse rounded-md bg-surface-container" />
        )}
        <div className="flex flex-col">
          <span className="font-titulo text-headline-sm text-primary">
            {cuenta.nombre} · {SIMBOLO[cuenta.moneda]}
          </span>
          <span className="font-mono text-body-sm text-on-surface-variant">
            CCI {formatearCci(cuenta.cci)}
          </span>
        </div>
        <p className="text-body-md text-on-surface-variant">
          Muéstralo para que te transfieran desde la app del Banco Amazónico. Solo lleva tu CCI: ni
          tu saldo ni tus datos personales.
        </p>
        <button
          type="button"
          onClick={alCerrar}
          className="h-11 w-full rounded-md bg-primary-container/8 text-label-md text-primary-container"
        >
          Listo
        </button>
      </div>
    </HojaInferior>
  )
}

function useSvgQr(texto: string): string | null {
  const [svg, setSvg] = useState<{ texto: string; svg: string } | null>(null)
  useEffect(() => {
    let vigente = true
    void QRCode.toString(texto, { type: 'svg', errorCorrectionLevel: 'M', margin: 1 }).then(
      (generado) => vigente && setSvg({ texto, svg: generado }),
    )
    return () => {
      vigente = false
    }
  }, [texto])
  return svg?.texto === texto ? svg.svg : null
}
