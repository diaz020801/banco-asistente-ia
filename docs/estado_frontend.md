# Estado del frontend y cómo retomarlo

Traspaso al 24/10/2026. Para retomar el trabajo en una sesión nueva de Claude o con otra persona.

## 1. Resumen

- Carpeta `frontend/`, rama **`feature/BAI-100-frontend`** (subida a GitHub). **No integrar en
  `develop`**: otro compañero hace un frontend en paralelo y al final se elige uno.
- **No cambiar el backend** desde el frontend: si hace falta algo, avisar primero.
- Avance: **fases 0 a 7 de 10 terminadas (~80 %)**. 301 pruebas (Vitest + MSW), 99,5 % de líneas,
  oxlint + Prettier + `tsc` sin errores. Cada fase se probó también contra el backend real.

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
| 8 | F-10: Playwright (MSW + humo contra backend real) + axe; evidencias en `docs/evidencias/` | **siguiente** |
| 9 | F-09: Capacitor Android, CA de Caddy, APK firmado, prueba en el celular con scrcpy | pendiente |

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

## 3. Mapa del código (`frontend/src/`)

| Carpeta | Qué hay |
|---|---|
| `api/` | `cliente.ts` (Bearer, `ErrorApi`, 401 → login), `sesion.ts`, `tipos.ts` (copiados de `backend/app/schemas/`), `auth.ts`, `banco.ts` |
| `lib/` | `dinero.ts` (montos como texto), `huella.ts`, `firma.ts` (HMAC), `fechas.ts` (hora de Lima), `formato.ts`, `preferencias.ts` |
| `sesion/` | `RutaProtegida`, `AvisoInactividad`, `ChipSesion`, `ganchos.ts` |
| `componentes/` | `Plantilla`, `NavegacionInferior`, `FilaMovimiento`, `EstadoCarga`; `ui/` con `Boton`, `Tarjeta`, `Chip`, `Monto`, `HojaInferior` (`<dialog>`), `EntradaCodigo` |
| `paginas/` | `ingreso/` (login + segundo factor), `inicio/`, `CuentaDetalle`, `Operaciones`, `Seguridad`, `Asistente` (provisional), `Catalogo` (solo desarrollo, `/diseno`) |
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
npm run lint; npm run typecheck; npm run build
```

## 5. Datos de prueba

Clientes de `docs/guia_backend_local.md` (clave `123456`). Estado de la base de desarrollo:

- **Luis (CE 001234567, tarjeta 4557 8977 7798 7650)**: TOTP ya enrolado en las pruebas. Secreto
  para Google Authenticator: `4H25GJRV6CQNMYVO6R72PO2SJS4MWLDX`. Tiene 5 dispositivos registrados y
  hizo 3 transferencias de prueba de S/ 1.00 a Carlos (saldo en soles: S/ 977.40). Su tarjeta sigue
  activa (las acciones de bloqueo del chat se dejaron sin confirmar y vencen solas).
- Carlos y Ana: sin TOTP (el primer ingreso muestra el QR).
- Tres claves o códigos errados bloquean la cuenta 30 min.

## 6. Qué sigue: fase 8 (F-10, Playwright + axe)

1. `@playwright/test` ya está instalado; falta `playwright.config.ts` y `npm run e2e`.
2. Flujos principales contra la app con MSW en el navegador (`msw/browser`, worker en `public/`),
   repetibles y sin backend: login + MFA, inicio, transferencia, bloqueo, chat con acción, asesor.
3. Humo contra el backend real (uvicorn + LLMFalso): login con TOTP de Luis y consulta de saldo.
   Los scripts de recorrido usados en cada fase son la base.
4. Accesibilidad con `@axe-core/playwright` en login, inicio, chat, confirmación y panel del asesor;
   resultado en `docs/evidencias/` con la fecha.
5. Automatizar la medición de la capa 1 contra el set del backend (fase 5) para la evidencia.

Fase 7 (hecha): `paginas/asesor/` (clave solo en memoria, bandeja con sondeo que no cuenta como
actividad, historial enmascarado, responder, cerrar). Para que funcione desde un navegador hubo que
corregir el CORS del backend (rama `feature/BAI-101-cors-cabeceras`, ya integrada en la rama del
frontend; **falta llevarla a `develop`** con un PR). Probado contra el backend real de punta a punta.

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

Empezar con: *"Lee CLAUDE.md, docs/estado_frontend.md y docs/guia_frontend.md. Seguimos con la
fase 8 del frontend en la rama feature/BAI-100-frontend."* Para el detalle visual, las pantallas
de `docs/stitch_asistente_virtual_bancario_ia/`. La conversación original se puede reabrir con
`claude --resume`.
