# Estado del frontend y cómo retomarlo

Traspaso al 24/10/2026. Para retomar el trabajo en una sesión nueva de Claude o con otra persona.

## 1. Resumen

- Carpeta `frontend/`, rama **`feature/BAI-100-frontend`** (subida a GitHub). **No integrar en
  `develop`**: otro compañero hace un frontend en paralelo y al final se elige uno.
- **No cambiar el backend** desde el frontend: si hace falta algo, avisar primero.
- Avance: **fases 0 a 3 de 10 terminadas (~40 %)**. 179 pruebas (Vitest + MSW), 99,5 % de líneas,
  oxlint + Prettier + `tsc` sin errores. Cada fase se probó también contra el backend real.

| Fase | Contenido | Estado |
|---|---|---|
| 0 | Rama y CLAUDE.md | ✅ |
| 1 | F-01: Vite + React 19 + TS + Tailwind 4, tokens del DESIGN.md, componentes base | ✅ |
| 2 | F-02 + F-07: login con teclado aleatorio, MFA (TOTP con enrolamiento, huella), inactividad | ✅ |
| 3 | F-03: posición consolidada, movimientos, tarjetas, barra inferior | ✅ |
| 4 | F-05: hoja de confirmación (step-up huella/TOTP), bloqueo de tarjeta, transferencia | **siguiente** |
| 5 | F-06: capa 1 de enmascarado en TS (CCI, cuenta, tarjeta con Luhn, DNI, correo, teléfono) | pendiente |
| 6 | F-04: chat con SSE (`fetch` + `ReadableStream`), acciones, derivación, fuentes | pendiente |
| 7 | F-08: panel del asesor (`/asesor`, sesión + `X-Asesor-Key`) | pendiente |
| 8 | F-10: Playwright (MSW + humo contra backend real) + axe; evidencias en `docs/evidencias/` | pendiente |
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
  para Google Authenticator: `4H25GJRV6CQNMYVO6R72PO2SJS4MWLDX`. Tiene 2 dispositivos registrados.
- Carlos y Ana: sin TOTP (el primer ingreso muestra el QR).
- Tres claves o códigos errados bloquean la cuenta 30 min.

## 6. Qué sigue: fase 4 (F-05)

1. `HojaConfirmacion` reutilizable (la usará también el chat): resumen de la operación + huella o
   TOTP. Huella = `POST /auth/biometria/desafio` con `Bearer access_token` y la `operacion` exacta
   (`transferencia`, `bloqueo` o `accion`), firmar con `firmarConHuella`, enviar
   `step_up: { metodo: "biometria", id_desafio, firma }`; TOTP = `{ metodo: "totp", codigo_totp }`.
2. Bloqueo de tarjeta en Operaciones: `POST /tarjetas/{id}/bloqueo` con `tipo` y `step_up`;
   409 si ya está en ese estado.
3. Formulario de transferencia: cuenta origen, CCI (20 dígitos) o cuenta destino, monto (texto),
   `GET /transferencias/titular?cci=` para mostrar a quién se envía, `POST /transferencias` con
   `X-Idempotency-Key` (un UUID por intención; el mismo al reintentar; 409 = ya hecha, no cobrar dos
   veces). Errores 400 (saldo insuficiente, monedas distintas), 403 (step-up inválido).
4. Agregar los accesos "Transferir" y "Bloquear tarjeta" en el inicio.

## 7. Para una sesión nueva con Claude

Empezar con: *"Lee CLAUDE.md, docs/estado_frontend.md y docs/guia_frontend.md. Seguimos con la
fase 4 del frontend en la rama feature/BAI-100-frontend."* Para el detalle visual, las pantallas
de `docs/stitch_asistente_virtual_bancario_ia/`. La conversación original se puede reabrir con
`claude --resume`.
