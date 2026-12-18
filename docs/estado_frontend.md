# Estado del frontend y cómo retomarlo

Traspaso al 25/10/2026. Para retomar el trabajo en una sesión nueva de Claude o con otra persona.

## 1. Resumen

- Carpeta `frontend/`, rama **`feature/BAI-100-frontend`**. El 25/10/2026 el equipo **eligió este
  frontend** (había otro en paralelo) y se integró en `develop` con un PR.
- **No cambiar el backend** desde el frontend: si hace falta algo, avisar primero.
- Avance: **fases 0 a 9 terminadas**. 345 pruebas (Vitest + MSW) + 18 e2e (Playwright) + humo
  real, oxlint + Prettier + `tsc` sin errores. Cada fase se probó también contra el backend real, y
  el 25/10/2026 se hizo el recorrido completo en un celular real (login con TOTP, huella,
  consultas, transferencias, chat y asesor): todo funcionó.

| Fase | Contenido | Estado |
|---|---|---|
| 0 | Rama y CLAUDE.md | ✅ |
| 1 | F-01: Vite + React 19 + TS + Tailwind 4, tokens del DESIGN.md, componentes base | ✅ |
| 2 | F-02 + F-07: login con teclado aleatorio, MFA (TOTP con enrolamiento, huella), inactividad | ✅ |
| 3 | F-03: posición consolidada, movimientos, tarjetas, barra inferior | ✅ |
| 4 | F-05: hoja de confirmación (step-up huella/TOTP), bloqueo de tarjeta, transferencia con idempotencia | ✅ |
| 5 | F-06: capa 1 de enmascarado en TS (CCI, cuenta, tarjeta con Luhn, DNI, correo, teléfono) | ✅ |
| 6 | F-04: chat con SSE (`fetch` + `ReadableStream`), acciones, derivación, fuentes | ✅ |
| 7 | F-08: panel del asesor (`/asesor`, sesión + `X-Asesor-Key`) | ✅ |
| 8 | F-10: Playwright (MSW + humo contra backend real) + axe; evidencias en `docs/evidencias/` | ✅ |
| 9 | F-09: Capacitor Android, CA de Caddy, APK firmado, prueba en el celular con scrcpy | ✅ (también APK sin cable por Cloudflare Tunnel, sección 6.1) |

F-11 (k6) ya está hecho por el backend en `qa/k6/`.

## 2. Decisiones tomadas

- **Lint con oxlint** (lo trae la plantilla de Vite), con jsx-a11y, vitest y complejidad ≤ 10.
- **Huella:** `@capgo/capacitor-native-biometric` 8.9. La clave del dispositivo se guarda con
  `setData` + `AccessControl.BIOMETRY_CURRENT_SET` (Keystore, BiometricPrompt con `CryptoObject`).
  En el navegador, **solo en desarrollo**, se simula con un botón (`src/lib/huella.ts`).
- El `access_token` vive **solo en memoria**; recargar = volver al login. Ocultar saldos y el id del
  dispositivo (no secreto, indexado por un hash del documento) sí van en `localStorage`.
- La inactividad se cuenta desde la última respuesta autenticada (cada petición renueva los 5 min en
  Redis); aviso 60 s antes; margen de 5 s. Una respuesta tardía de una sesión anterior no renueva
  ni cierra la nueva (contador `sesion.generacion()`).
- En pantalla solo datos reales (nada de la telemetría inventada de Stitch).
- Aprobado: formulario de transferencia manual y bloqueo desde Operaciones (fase 4); se quitaron
  los botones de Stitch sin backend (Pagar servicios, Yape/Plin, Consejo presupuestal).

- **Cuentas recordadas (25/10/2026, como la app del BCP):** con "Recordar en este celular"
  (desactivado por defecto) el login solo pide la clave con teclado aleatorio y el segundo factor;
  sigue enviando documento + tarjeta + posiciones al backend (especificación, línea 91; RNF-03 sin
  cambios). En el APK se guardan **cifrados en el Keystore** (`setData` sin control biométrico); en
  el navegador solo en desarrollo; en pantalla solo nombre y últimos 4 dígitos. Se recuerda solo
  tras pasar el segundo factor. La regla "nunca guardar el número completo de una tarjeta" es de la
  base del backend y sigue intacta. Botones de solo ícono con nombre en texto `sr-only` (axe).

- **Nueva conversación (25/10/2026):** botón en la cabecera del chat y, mientras la conversación
  está derivada, en la tarjeta del asesor. La derivada queda en la bandeja del asesor y el cliente
  sigue con la IA en otra (`POST /chat/conversaciones`); el backend no cambió. El sondeo solo aplica
  respuestas de la conversación actual.
- **QR para transferir, al estilo Yape (26/10/2026):** cada cuenta tiene "Mi QR" (botón junto a
  copiar CCI, en Inicio y en el detalle) y Operaciones tiene "Pagar con QR" (`/escanear`). El QR
  solo lleva `bancoamazonico://pagar?v=1&cci=<20 dígitos>&moneda=PEN|USD` (`lib/qr.ts`, formato
  estricto: cualquier otro QR se rechaza). Al leerlo se abre `/transferir?cci=…&moneda=…` con el
  destino lleno, la cuenta de la misma moneda, el titular visible y el foco en el monto; sigue la
  misma hoja de step-up e idempotencia. Lectura con la cámara del WebView (`getUserMedia`) y
  `jsqr`, o desde una imagen de la galería; el QR se dibuja con `qrcode` como SVG. Sin plugin
  nativo: el APK solo agrega el permiso `CAMERA` (opcional). El backend no cambió.
- **Celulares probados:** Redmi Note 12S (`2303ERA42L`) y Redmi Note 11 Pro+ 5G (`21091116UG`),
  ambos con el APK por USB (`adb -s <serie> install -r …` y `adb -s <serie> reverse tcp:8443 tcp:8443`).

## 3. Mapa del código (`frontend/src/`)

| Carpeta | Qué hay |
|---|---|
| `api/` | `cliente.ts` (Bearer, `ErrorApi`, 401 → login), `sesion.ts`, `tipos.ts` (copiados de `backend/app/schemas/`), `auth.ts`, `banco.ts` |
| `lib/` | `dinero.ts` (montos como texto), `huella.ts`, `firma.ts` (HMAC), `fechas.ts` (hora de Lima), `formato.ts`, `preferencias.ts`, `qr.ts` (contenido del QR), `camara.ts` (cámara + jsQR) |
| `sesion/` | `RutaProtegida`, `AvisoInactividad`, `ChipSesion`, `ganchos.ts` |
| `componentes/` | `Plantilla`, `NavegacionInferior`, `FilaMovimiento`, `EstadoCarga`; `ui/` con `Boton`, `Tarjeta`, `Chip`, `Monto`, `HojaInferior` (`<dialog>`), `EntradaCodigo` |
| `paginas/` | `ingreso/` (login + segundo factor), `inicio/`, `CuentaDetalle`, `Operaciones`, `transferir/` (formulario, `EscanearQr`), `Seguridad`, `Asistente` (provisional), `Catalogo` (solo desarrollo, `/diseno`) |
| `pruebas/` | `preparar.ts`, `utilidades.tsx` (`renderizarRuta`), `mocks/` (MSW con los esquemas reales) |

## 4. Cómo levantar todo (PowerShell)

```powershell
# Backend (ver docs/guia_backend_local.md)
docker compose -f infra/docker-compose.yml up -d db redis
cd backend; .\.venv\Scripts\Activate.ps1
$env:LLM_PROVEEDOR="falso"; uvicorn app.main:app --reload --no-access-log

# Frontend (otra terminal)
cd frontend
npm install
npm run dev          # http://localhost:5173  (catálogo de componentes en /diseno)
npm test             # Vitest;  npm run cobertura
npm run e2e          # Playwright con MSW (levanta Vite en modo mocks, puerto 5174)
npm run evidencias   # todo lo anterior + axe → docs/evidencias/frontend_calidad_<fecha>.md
npm run lint; npm run typecheck; npm run build
```

## 5. Datos de prueba

Clientes de `docs/guia_backend_local.md` (Carlos, Ana y Luis con clave `123456`). Para la
exposición la semilla trae además las cuentas del equipo, con sus nombres reales y el resto de los
datos inventados: **Jorge Antonio Diaz Ancco** (DNI 72418365, clave 482915), **Mark Anthony
Villasante Aracayo** (DNI 73529476, clave 222210) y **Korven Joshua Pereira Rampas** (DNI 74630587,
clave 735164); las tarjetas están en la misma tabla. Personas con datos reales que no deben subirse:
`backend/scripts/clientes_locales.json` (en `.gitignore`, formato en el `.example.json`).
Estado de la base de desarrollo:

- **Luis (CE 001234567, tarjeta 4557 8977 7798 7650)**: TOTP ya enrolado en las pruebas. Secreto
  para Google Authenticator: `4H25GJRV6CQNMYVO6R72PO2SJS4MWLDX`. Tiene 5 dispositivos registrados y
  hizo 3 transferencias de prueba de S/ 1.00 a Carlos (saldo en soles: S/ 977.40). Su tarjeta sigue
  activa (las acciones de bloqueo del chat se dejaron sin confirmar y vencen solas).
- Carlos y Ana: sin TOTP (el primer ingreso muestra el QR).
- Tres claves o códigos errados bloquean la cuenta 30 min.

## 6. APK de Android (fase 9)

```powershell
.\infra\demo.ps1 -Scrcpy           # Docker + Caddy (TLS 1.3) + Ollama + CA + adb reverse + scrcpy
cd frontend
npm run apk -- --instalar          # build web → cap sync → APK firmado → adb install + adb reverse
```

- **JDK 21** (Capacitor 8 compila con Java 21): Temurin 21 portable en
  `C:\Users\USUARIO\.jdks\jdk-21.0.12.1+1` (checksum oficial verificado). `npm run apk` lo usa solo
  para Gradle (o `JAVA_HOME_21`); el `JAVA_HOME` del sistema sigue en el JDK 17.
- **Firma:** keystore y claves fuera del repo en `C:\Users\USUARIO\.banco-amazonico\`
  (`banco-amazonico.jks` + `firma.properties`). Sin ellos el APK sale sin firmar. **No perder ese
  keystore**: un APK firmado con otra clave no se instala encima del anterior.
- **CA de Caddy:** `npm run apk` copia `infra\caddy_root.crt` a `res/raw` (no se sube);
  `network_security_config.xml` la acepta solo para `localhost`. Si se borra el volumen
  `caddy_datos`, exportar la CA de nuevo (`demo.ps1`) y recompilar.
- **MIUI (Redmi):** el celular debe estar **desbloqueado** al instalar ("Instalar vía USB" activo).
  MIUI bloquea los toques simulados por `adb` (`INJECT_EVENTS`): el recorrido se hace a mano o con
  scrcpy.
- Verificado: APK firmado, `targetSdk 36`, permisos `USE_BIOMETRIC`, CA y `networkSecurityConfig`
  dentro; en el Redmi la app abre y carga el teclado aleatorio del backend por
  `https://localhost:8443` (TLS 1.3 con la CA de Caddy, de punta a punta por USB).
- Recorrido manual hecho el 25/10/2026 (login con TOTP, huella, inicio, transferencia, chat): todo
  funciona, también la huella. Opcional: el bundle pesa 512 kB (carga bajo demanda de pantallas).

### 6.1 Sin cable: Cloudflare Tunnel (plan B de la demo)

```powershell
.\infra\demo.ps1 -SinBuild         # la pila tiene que estar corriendo
.\infra\tunel.ps1 -Apk             # abre el túnel y compila el APK con su dirección
.\infra\tunel.ps1 -Cerrar          # al terminar
```

- `cloudflared` (ejecutable oficial, sin instalar ni cuenta) queda en
  `~\.banco-amazonico\bin\`; el script lo descarga si falta. Abre una conexión de salida y Cloudflare
  entrega `https://<palabras>.trycloudflare.com`, que reenvía a Caddy (`https://localhost:8443`,
  con el Host `localhost` y verificando el certificado con la CA de Caddy). El backend no cambió: el
  origen de la app sigue siendo `https://localhost`, que el CORS ya permite.
- `npm run apk -- --api=<url>` compila con `VITE_API_URL=<url>/api/v1` y deja
  `C:\Users\USUARIO\.banco-amazonico\banco-amazonico-tunel.apk` (fuera de `build/`, que Gradle
  limpia en cada compilación). Se pasa al celular por WhatsApp o Drive
  (pide permitir "instalar apps desconocidas"). Como el `appId` es el mismo, en un celular reemplaza
  al APK del cable (y al revés). Los dos se compilan en `build/`: después del túnel, `npm run apk`
  vuelve a generar `app-release.apk` (cable) sin borrar el del túnel.
- **La dirección cambia cada vez que se abre el túnel** y va dentro del APK: al reabrirlo hay que
  recompilar y reinstalar. Una dirección fija necesita cuenta de Cloudflare y un dominio propio.
- La laptop sigue siendo el servidor (encendida, con Docker y Ollama). Mientras el túnel esté
  abierto la pantalla de login es pública: cerrarlo al terminar.
- Probado el 25/10/2026: login + TOTP, cuentas y chat por el túnel; el SSE llega por partes (54
  fragmentos entre 11,2 s y 12,9 s), Cloudflare no lo retiene.

Fase 8 (hecha): `npm run e2e` (13 pruebas en Chrome modo Pixel 7 con MSW en el navegador; el worker
se quita del build), `npm run e2e:real` (humo contra el backend real; se omite sin las variables
`E2E_*`), axe WCAG 2.1 AA en 17 pantallas y estados con 0 violaciones, el set de RNF-02 del backend
como fixture (0/391 con la capa 1, prueba permanente) y `npm run evidencias`, que escribe
`docs/evidencias/frontend_calidad_<fecha>.md`. axe obligó a oscurecer el naranja de los botones
(`--color-accion` #C84C00; #FF7800 con texto blanco daba 2,6:1) y un poco el verde, el celeste y el
rojo, y a cambiar `aria-label` en `<span>` por texto `sr-only`.

Fase 7 (hecha): `paginas/asesor/` (clave solo en memoria, bandeja con sondeo que no cuenta como
actividad, historial enmascarado, responder, cerrar). Para que funcione desde un navegador hubo que
corregir el CORS del backend (rama `feature/BAI-101-cors-cabeceras`, ya integrada en la rama del
frontend y en `develop` con el PR #1). Probado contra el backend real de punta a punta.

Fase 6 (hecha): `paginas/asistente/` con `useChat` (reducer puro `estadoChat.ts`), lector SSE propio
(`lib/sse.ts`, maneja `
`, pings y trozos partidos), chips con datos reales (intención,
confianza, origen, ttft, fuentes, modelo y color), acciones con `HojaConfirmacion`
(`operacion: { tipo: 'accion' }`), derivación con sondeo del historial cada 4 s que **no** cuenta
como actividad del cliente (`renovarActividad: false`): si el cliente deja el celular 5 min, igual
se cierra la sesión. Probado contra el backend real (saldo, transferencia por chat confirmada con
huella, bloqueo preparado sin confirmar, derivación, respuesta y cierre del asesor por su API).

Fase 5 (hecha): capa 1 con el mismo algoritmo que la capa 2 del backend + DNI agrupado. Evidencia en
`docs/evidencias/rnf02_capa1_app_2026-10-24.md`: 0 de 391 datos del set del backend y 0 de 1 000 del
corpus propio; 0 diferencias con la capa 2 (sin Presidio) en 321 mensajes.

Fase 4 (hecha): `componentes/HojaConfirmacion.tsx` es genérica (`operacion`, `ejecutar(prueba)`), la
reutiliza el chat con `operacion: { tipo: 'accion', id_accion }` y
`POST /chat/acciones/{id}/confirmar`. La idempotencia se probó contra el backend real con un corte
de red simulado (Playwright): el saldo bajó una sola vez y el reintento recibió 409.

Corrección: `GET /transferencias/titular` SÍ exige sesión (dependencia `usuario_actual` a nivel de
router en `main.py`; sin token responde 401). Una observación anterior de este documento era
incorrecta.

**CORS (resuelto en BAI-101):** el backend solo permitía `Authorization`, `Content-Type` y
`X-Idempotency-Key`; el preflight con `X-Asesor-Key` / `X-Admin-Key` respondía 400. Se agregaron a
`allow_headers` con su prueba (382 pruebas, 99,70 %). Ojo: no cambiar de rama con `npm run dev`
corriendo (`develop` no tiene `frontend/` y Vite pierde el CSS); reiniciar Vite si pasa.

## 7. Para una sesión nueva con Claude

Empezar con: *"Lee CLAUDE.md, docs/estado_frontend.md y docs/guia_frontend.md."* y decir qué
sigue (pendientes opcionales: CI del frontend, carga bajo demanda de pantallas; cierre: evidencias,
`develop` → `main`, tag v1.0.0). Para el detalle visual, las pantallas
de `docs/stitch_asistente_virtual_bancario_ia/`. La conversación original se puede reabrir con
`claude --resume`.
