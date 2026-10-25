// Compila el APK firmado de la demo (F-09). Uso (desde frontend/):
//   npm run apk              → android/app/build/outputs/apk/release/app-release.apk
//   npm run apk -- --instalar → además lo instala en el celular conectado y hace adb reverse
// Requisitos: JDK 21 (Capacitor 8), Android SDK, infra/caddy_root.crt (lo exporta infra/demo.ps1)
// y ~/.banco-amazonico/firma.properties para firmar.
import { spawnSync } from 'node:child_process'
import { copyFileSync, existsSync, readdirSync } from 'node:fs'
import { homedir } from 'node:os'
import { join, resolve } from 'node:path'

const raiz = resolve('..')
const instalar = process.argv.includes('--instalar')

function paso(titulo, comando, opciones = {}) {
  console.log(`\n▶ ${titulo}\n  ${comando}`)
  const r = spawnSync(comando, { shell: true, stdio: 'inherit', ...opciones })
  if (r.status !== 0) {
    console.error(`✘ Falló: ${titulo}`)
    process.exit(1)
  }
}

// JDK 21: JAVA_HOME_21 o el que esté en ~/.jdks (no se toca el JAVA_HOME del sistema).
function jdk21() {
  if (process.env.JAVA_HOME_21) return process.env.JAVA_HOME_21
  const carpeta = join(homedir(), '.jdks')
  const encontrado = existsSync(carpeta) && readdirSync(carpeta).find((d) => /^jdk-21/.test(d))
  if (!encontrado) {
    console.error('✘ Falta JDK 21 (Capacitor 8). Defina JAVA_HOME_21 o descomprímalo en ~/.jdks')
    process.exit(1)
  }
  return join(carpeta, encontrado)
}

const ca = join(raiz, 'infra', 'caddy_root.crt')
if (!existsSync(ca)) {
  console.error('✘ Falta infra/caddy_root.crt: ejecute .\\infra\\demo.ps1 (lo exporta de Caddy)')
  process.exit(1)
}
copyFileSync(ca, join('android', 'app', 'src', 'main', 'res', 'raw', 'caddy_root.crt'))
console.log('✓ CA de Caddy copiada a res/raw (el APK confía en ella solo para localhost)')

const firmado = existsSync(join(homedir(), '.banco-amazonico', 'firma.properties'))
if (!firmado) console.warn('⚠ Sin ~/.banco-amazonico/firma.properties: el APK saldrá sin firmar')

const entorno = {
  ...process.env,
  JAVA_HOME: jdk21(),
  ANDROID_HOME:
    process.env.ANDROID_HOME ?? join(process.env.LOCALAPPDATA ?? homedir(), 'Android', 'Sdk'),
}

paso('Build de la web (producción: API en https://localhost:8443)', 'npm run build')
paso('Capacitor: copiar la web y los plugins a Android', 'npx cap sync android')
// Ruta completa al wrapper: cmd puede tener NoDefaultCurrentDirectoryInExePath y no buscar en la
// carpeta actual.
const gradlew = resolve('android', process.platform === 'win32' ? 'gradlew.bat' : 'gradlew')
paso('Gradle: APK de release', `"${gradlew}" assembleRelease`, { cwd: 'android', env: entorno })

const apk = join(
  'android/app/build/outputs/apk/release',
  firmado ? 'app-release.apk' : 'app-release-unsigned.apk',
)
console.log(`\n✓ APK: frontend/${apk}`)

if (instalar) {
  paso('Instalar en el celular', `adb install -r "${apk}"`)
  paso('Túnel USB al backend (TLS 1.3 de punta a punta)', 'adb reverse tcp:8443 tcp:8443')
}
