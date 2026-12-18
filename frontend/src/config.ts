// En desarrollo: uvicorn local (docs/guia_backend_local.md). En el APK: Caddy con TLS 1.3 por
// `adb reverse tcp:8443 tcp:8443` (docs/guia_frontend.md, sección 1).
const URL_POR_DEFECTO = import.meta.env.DEV
  ? 'http://127.0.0.1:8000/api/v1'
  : 'https://localhost:8443/api/v1'

export const API_URL: string = import.meta.env.VITE_API_URL || URL_POR_DEFECTO
