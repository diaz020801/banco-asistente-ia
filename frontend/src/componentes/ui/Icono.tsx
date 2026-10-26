// Material Symbols empaquetado (@fontsource-variable): el APK no depende de Google Fonts.

interface Props {
  nombre: string
  relleno?: boolean
  className?: string
  // Con etiqueta el ícono se anuncia; sin ella es decorativo.
  etiqueta?: string
}

export function Icono({ nombre, relleno = false, className = '', etiqueta }: Props) {
  return (
    <span
      className={`icono ${relleno ? 'icono-relleno' : ''} ${className}`}
      aria-hidden={etiqueta ? undefined : true}
      role={etiqueta ? 'img' : undefined}
      aria-label={etiqueta}
    >
      {nombre}
    </span>
  )
}
