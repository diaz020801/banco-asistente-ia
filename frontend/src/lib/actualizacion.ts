// Aviso de versión nueva del APK (entrega continua). La CD publica cada versión aprobada como un
// GitHub Release con el APK adjunto y la línea "versionCode: N" en sus notas; la app compara ese
// número con el suyo. Solo lee datos públicos de GitHub: no envía nada del cliente.
import { z } from 'zod'

export const URL_ULTIMA_VERSION =
  'https://api.github.com/repos/diaz020801/banco-asistente-ia/releases/latest'

// Lo fija la CD al compilar el APK. En desarrollo y en las pruebas vale 0: no se busca nada.
export const VERSION_APP = Number(import.meta.env.VITE_VERSION_CODE ?? 0)

// Nombre visible de la versión ("1.0.5"); también lo fija la CD. Fuera del APK de la CD: "desarrollo".
export const NOMBRE_VERSION_APP: string = import.meta.env.VITE_VERSION_NAME || 'desarrollo'

export interface Actualizacion {
  version: string
  url: string
}

const esquemaRelease = z.object({
  tag_name: z.string(),
  body: z.string().nullable(),
  assets: z.array(z.object({ name: z.string(), browser_download_url: z.url() })),
})

export function codigoDeVersion(notas: string | null): number {
  return Number(/versionCode:\s*(\d+)/.exec(notas ?? '')?.[1] ?? 0)
}

// null si no hay versión nueva o si no se pudo consultar: el aviso nunca bloquea la app.
export async function buscarActualizacion(
  versionActual = VERSION_APP,
  pedir: typeof fetch = fetch,
): Promise<Actualizacion | null> {
  if (!versionActual) return null
  try {
    const respuesta = await pedir(URL_ULTIMA_VERSION, {
      headers: { Accept: 'application/vnd.github+json' },
    })
    if (!respuesta.ok) return null
    const release = esquemaRelease.safeParse(await respuesta.json())
    if (!release.success) return null
    const apk = release.data.assets.find((a) => a.name.endsWith('.apk'))
    if (!apk || codigoDeVersion(release.data.body) <= versionActual) return null
    return { version: release.data.tag_name, url: apk.browser_download_url }
  } catch {
    return null
  }
}
