import type { CapacitorConfig } from '@capacitor/cli'

// APK de Android (F-09). La app se sirve desde https://localhost dentro del WebView (origen
// permitido por el CORS del backend) y llama a https://localhost:8443 (Caddy, solo TLS 1.3), que el
// cable USB lleva a la laptop con `adb reverse tcp:8443 tcp:8443`.
const config: CapacitorConfig = {
  appId: 'pe.edu.unamad.bancoamazonico',
  appName: 'Banco Amazónico',
  webDir: 'dist',
  server: { androidScheme: 'https' },
  android: {
    // Sin contenido mixto ni depuración remota del WebView en el APK de la demo.
    allowMixedContent: false,
    webContentsDebuggingEnabled: false,
  },
}

export default config
