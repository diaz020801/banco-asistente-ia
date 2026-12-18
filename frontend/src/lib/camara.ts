import jsQR from 'jsqr'

// Lector de QR con la cámara del WebView (getUserMedia) y jsQR, sin plugin nativo: funciona igual
// en el APK (Capacitor pide el permiso CAMERA de Android) y en el navegador. También lee una imagen
// de la galería, por si el QR llegó por WhatsApp.

export async function abrirCamara(video: HTMLVideoElement): Promise<() => void> {
  const flujo = await navigator.mediaDevices.getUserMedia({
    video: { facingMode: 'environment' },
    audio: false,
  })
  video.srcObject = flujo
  await video.play()
  return () => {
    for (const pista of flujo.getTracks()) pista.stop()
    video.srcObject = null
  }
}

function leerLienzo(fuente: CanvasImageSource, ancho: number, alto: number): string | null {
  if (!ancho || !alto) return null
  const lienzo = document.createElement('canvas')
  lienzo.width = ancho
  lienzo.height = alto
  const contexto = lienzo.getContext('2d', { willReadFrequently: true })
  if (!contexto) return null
  contexto.drawImage(fuente, 0, 0, ancho, alto)
  const { data } = contexto.getImageData(0, 0, ancho, alto)
  return jsQR(data, ancho, alto)?.data ?? null
}

export function leerCuadro(video: HTMLVideoElement): string | null {
  return leerLienzo(video, video.videoWidth, video.videoHeight)
}

// Las fotos grandes se reducen: jsQR es más rápido y un QR se lee bien a 1000 px.
const LADO_MAXIMO = 1000

export async function leerArchivo(archivo: File): Promise<string | null> {
  const imagen = await createImageBitmap(archivo)
  const escala = Math.min(1, LADO_MAXIMO / Math.max(imagen.width, imagen.height))
  const texto = leerLienzo(
    imagen,
    Math.round(imagen.width * escala),
    Math.round(imagen.height * escala),
  )
  imagen.close()
  return texto
}
