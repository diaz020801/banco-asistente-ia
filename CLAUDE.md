# Banco Amazónico: asistente virtual bancario con IA

Proyecto del curso **Calidad aplicada a los sistemas de información** (UNAMAD, Ingeniería de Sistemas e
Informática). Entrega: **martes 3 de noviembre de 2026**.

Es un banco **emulado** (datos de prueba, sin dinero real) cuyo protagonista es un **asistente con IA**
que debe cumplir los 5 requisitos no funcionales (RNF) de nuestra exposición. Cada RNF necesita una
**prueba automática que produzca un número**; esos números son la evidencia que se entrega.

## Documentos (léelos antes de planear)

| Archivo | Para qué sirve |
|---|---|
| `AGENTS.md` | **Guía para otro asistente de IA (Codex)** que recibe la carpeta: instalación paso a paso, verificaciones, cuentas de prueba y problemas conocidos |
| `docs/estado_frontend.md` | **Traspaso del frontend (25/10/2026):** fases hechas, decisiones, mapa del código y qué sigue. Leerlo para retomar el frontend |
| `docs/estado_backend.md` | **Traspaso (24/10/2026):** qué está hecho, resultados de los 5 RNF, cómo levantar todo y cómo retomar RNF-05. Leerlo al empezar una sesión nueva |
| `docs/especificacion_rnf.md` | **La especificación.** Los 5 RNF, el trade-off y la propuesta técnica. Si algo choca con otro documento, manda este |
| `docs/CONTENIDO_BACKEND_BANCO.md` | Plan completo: flujo del chat, cómo se mide cada RNF, tecnologías, modelo de datos (sección 8), endpoints (sección 9), tareas y cronograma |
| `docs/teoria_backend.md` | Orden de trabajo del backend (de un proyecto anterior). Ajustes en la sección 13.1 de CONTENIDO_BACKEND_BANCO.md |
| `docs/stitch_asistente_virtual_bancario_ia/` | Pantallas de referencia del frontend (`screen.png`, `code.html`) y `DESIGN.md`. Solo para el frontend y para entender qué pide cada pantalla al backend |
| `docs/guia_frontend.md` | **Contrato de la API para la app:** login con teclado aleatorio, MFA, huella, chat SSE, errores, certificado del APK |
| `docs/guia_backend_local.md` | Cómo levantar el backend en desarrollo (sin Ollama) y los clientes de prueba |

La monografía "FinBank Mobile" **no es parte del proyecto**. Solo es un ejemplo de plan de calidad. Sus
RNF, cifras (99.999 %, 5,000 TPS) y stack (Java, Kubernetes, Kafka) no aplican aquí.

## Regla de diseño más importante

**La IA no toca el dinero.** Solo entiende lo que pidió el cliente y redacta la respuesta. Consultar
saldos, transferir o bloquear una tarjeta lo hace el backend con código normal contra PostgreSQL. Todo lo
que cambia datos se crea como **acción pendiente** y se ejecuta solo después de una confirmación del
cliente (huella o TOTP, "step-up"). Las respuestas críticas salen de plantillas con datos reales, no de
texto generado por el modelo. **El LLM tampoco decide intenciones críticas** (saldo, movimientos,
transferencia, bloqueo): solo las reglas; si únicamente el modelo cree que es crítica, se deriva al
asesor (decidido el 23/10/2026: sin reglas acertó 96,7 % con errores de confianza 0,9–1,0). Modelo de
la demo: `llama3.1:8b`.

## Stack

- Backend: **Python 3.12** (decidido el 22/10/2026: es la versión instalada), **FastAPI** (async), **PostgreSQL**, **SQLAlchemy 2 async**, **Alembic**,
  **Pydantic v2** (`pydantic-settings`), **pytest** + `pytest-asyncio` + `httpx`.
- IA: **Ollama** (`llama3.1:8b` cuantizado y `bge-m3` para embeddings), **Presidio** + spaCy
  `es_core_news_md`, **pgvector** para el RAG. Sin LangChain ni LlamaIndex. Nada de modelos en la nube.
- Seguridad: Argon2 (`pwdlib`), PyJWT, `pyotp`, `cryptography` (AES-256-GCM), `slowapi`.
- Infra: Redis, Caddy (solo TLS 1.3), Docker Compose.
- Frontend: **React + Vite + TypeScript** (estricto) + **Tailwind** + **Capacitor** (APK Android),
  React Router, TanStack Query, Zod. Pruebas con **Vitest** + Testing Library + **MSW** y
  **Playwright** + `@axe-core/playwright`. Fuentes empaquetadas con `@fontsource` (el APK no depende
  de Google Fonts).
- **Backend terminado** (24/10/2026). Desde el 24/10/2026 trabajamos el **frontend** en `frontend/`,
  rama `feature/BAI-100-frontend`. Había otro frontend en paralelo; el 25/10/2026 el equipo
  **eligió este** y se integró en `develop`.
- **No cambiar el backend** desde el trabajo del frontend: si la app necesita algo distinto (un campo,
  una ruta, un error), avisar primero. El contrato está en `docs/guia_frontend.md` y en la sección 9
  de CONTENIDO_BACKEND_BANCO.md.

## Convenciones

- Tablas en **singular** y minúsculas; clave primaria `id_<tabla>`; todas las tablas llevan `created_at`,
  `updated_at`, `created_by`, `is_active`.
- Dinero siempre `NUMERIC(14,2)` (nunca `float`). Fechas siempre `TIMESTAMPTZ`.
- API bajo `/api/v1`, sustantivos en plural, códigos HTTP correctos: 200, 201, 400, 401, 403, 404,
  409 (idempotencia duplicada), 422, 429. Operaciones de débito con header `X-Idempotency-Key`.
- Código en Python con `snake_case`; clases en `PascalCase`; constantes en `UPPER_SNAKE_CASE`.
  Complejidad ciclomática ≤ 10 por función (radon). Estilo con ruff.
- Pydantic: esquemas separados de entrada (`*Crear`) y de salida (`*Salida`). El servidor decide lo que
  puede decidir (hora, números de secuencia, saldos); el cliente nunca.
- Nunca confiar en lo que llega de afuera: toda entrada se valida en el backend.

### Frontend

- Componentes y tipos en `PascalCase`, funciones y variables en `camelCase`, en español como el
  backend (`Monto`, `HojaConfirmacion`, `leerEventos`). Los campos de la API se usan tal cual vienen
  (`id_cuenta`, `saldo_despues`).
- **Dinero como texto** (`"4850.75"`): se formatea para mostrarlo, nunca se opera con `number`.
- El `access_token` vive **solo en memoria**, nunca en `localStorage`. Cualquier 401 → login.
- La URL de la API sale de `VITE_API_URL` (`http://127.0.0.1:8000/api/v1` en desarrollo,
  `https://localhost:8443/api/v1` en el APK).
- En pantalla solo **datos reales** del backend (intención, confianza, modelo, `ttft_ms`, chips de
  enmascarado). Nada de telemetría inventada como la de Stitch; etiquetas RNF con la numeración del PPT.
- Los mocks de MSW copian los esquemas reales de `backend/app/schemas/`.
- Estilo con **oxlint** (trae la plantilla de Vite: reglas de React, hooks, jsx-a11y, vitest y
  complejidad ≤ 10) + Prettier; `tsc --noEmit` sin errores. Cobertura de Vitest ≥ 80 %.

## Reglas que no se rompen

- **Nunca** enviar datos personales (DNI, CCI, tarjeta, cuenta, correo, teléfono) al LLM, ni escribirlos
  en logs, ni en `mensaje.contenido_enmascarado`.
- **Nunca** guardar el número completo de una tarjeta: solo los últimos 4 dígitos + hash.
- **Nunca** subir `.env` ni claves al repositorio. Mantén `.env.example` con valores falsos.
- El esquema de la base **solo cambia con migraciones de Alembic**, nunca con SQL a mano.
- Todo endpoint de cuentas, tarjetas, transferencias y chat depende de `usuario_actual` (RNF-03).
- Los tests **nunca llaman al LLM real**: usan `LLMFalso`. La interfaz del LLM tiene dos
  implementaciones (Ollama y `LLMFalso`).
- Cada tarea entra con sus pruebas. Cobertura del backend ≥ 80 %.
- La app **nunca** envía al chat un CCI, cuenta o tarjeta sin enmascarar (capa 1, F-06): van como
  marcadores en `contenido` y el valor real solo en `entidades`. DNI, correo y teléfono se enmascaran
  sin enviar el valor.

## Forma de trabajo

- **Plan primero.** Antes de escribir código, propón el plan de la fase y espera mi aprobación.
- Una fase o tarea a la vez. Al terminar: corre ruff y pytest (backend) o
  `npm run lint; npm run typecheck; npm test` (frontend), y resume en pocas líneas qué quedó hecho,
  qué falta y qué decisión tomaste.
- Si algo del documento es ambiguo o dos documentos se contradicen, **pregúntame** en vez de suponer.
- Trabaja en una rama por tarea: `feature/BAI-NNN-descripcion`. Commits convencionales:
  `feat(auth): agrega verificación TOTP [BAI-012]`. Puedes hacer commits cuando yo te lo pida.
  **No hagas `git push` ni cambies la configuración global de Git sin que yo lo pida.**
- Entorno de mi laptop: Windows con PowerShell. Da los comandos para PowerShell.
- Cuando algo se mide (latencia, acierto, p95), guarda el resultado en `docs/evidencias/` con la fecha.

## Orden de trabajo del backend (por capas, cada capa funcionando antes de la siguiente)

1. Repo, entorno virtual, `config.py`, base de datos, Alembic, modelos, script de semilla, endpoints mock.
2. Login (Argon2, teclado aleatorio, bloqueo a los 3 intentos), TOTP, JWT con inactividad de 5 min.
3. Cuentas, movimientos, tarjetas, transferencias con idempotencia, acciones pendientes.
4. Chat con `LLMFalso` y clasificador por reglas, con SSE.
5. Enmascarado con Presidio y reconocedores peruanos (DNI, CCI, tarjeta con Luhn, cuenta).
6. Ollama real, RAG con pgvector, caché, derivación a asesor.
7. Blue-Green del modelo, Docker Compose, Caddy, CI y pruebas de cada RNF.

## Orden de trabajo del frontend (plan aprobado el 24/10/2026)

Cada fase con sus pruebas y probada a mano contra el backend real (`docs/guia_backend_local.md`).

1. F-01: proyecto, Tailwind con los tokens de `DESIGN.md`, componentes base, Vitest y MSW.
2. F-02 + F-07: login con teclado aleatorio (se envían posiciones), MFA (TOTP con enrolamiento,
   huella), registro del dispositivo, aviso y cierre por 5 min de inactividad. Primero se prueba el
   plugin de huella; plan B: huella para entrar + TOTP en las operaciones.
3. F-03: posición consolidada, movimientos, ocultar saldos, tarjetas.
4. F-05: hoja de confirmación (step-up con huella o TOTP) para acciones del chat, bloqueo y
   transferencia; formulario de transferencia con `X-Idempotency-Key`.
5. F-06: capa 1 de enmascarado en TypeScript con pruebas.
6. F-04: chat con SSE (`fetch` + `ReadableStream`), acciones, derivación, fuentes.
7. F-08: panel del asesor (`/asesor`, sesión + `X-Asesor-Key`).
8. F-10: Playwright (con MSW y humo contra el backend real) + axe; evidencias en `docs/evidencias/`.
9. F-09: Capacitor Android, CA de Caddy, APK firmado, prueba en el celular con scrcpy.

F-11 (k6) ya está en `qa/k6/`.

```powershell
cd frontend
npm install
npm run dev          # http://localhost:5173 (backend en http://127.0.0.1:8000)
npm test             # Vitest
npm run e2e          # Playwright con MSW (sin backend)
npm run e2e:real     # humo contra el backend real (variables E2E_*, ver e2e/real.spec.ts)
npm run evidencias   # lint + tipos + Vitest + Playwright + axe → docs/evidencias/
npm run apk -- --instalar   # APK firmado (JDK 21 en ~/.jdks) + adb install + adb reverse
..\infra\tunel.ps1 -Apk     # sin cable: Cloudflare Tunnel + ~/.banco-amazonico/banco-amazonico-tunel.apk (cerrar con -Cerrar)
```

## Decisiones pendientes (no las resuelvas tú: pregúntame)

- ~~Entidades sensibles en transferencias por chat~~ **Decidido (22/10/2026):** campo aparte
  `entidades` en `MensajeCrear` (`{"[CCI_1]": "002..."}`), sobre TLS. El servidor lo valida y lo usa
  solo para armar la acción pendiente; nunca va al LLM, a `mensaje` ni a los logs.
- **RNF-05, set de prueba:** las 700 consultas de `qa/dataset/consultas_prueba.jsonl` las escribe un
  integrante que NO ajusta el clasificador (ver `qa/dataset/README.md`).
- ~~Caché semántica~~ **Decidido (23/10/2026):** Redis normal y similitud coseno calculada en la
  aplicación (numpy), embeddings bge-m3 en CPU. Umbral 0,92 **y** firma de entidades (números con
  unidad y moneda) idéntica; la clave incluye color y versión del modelo. Solo respuestas
  informativas; se consulta antes de clasificar con el LLM. Ollama con `OLLAMA_NUM_PARALLEL=4`.
  Capacidad medida con la mezcla de la sección 5: p95 de ttft ≤ 1,5 s hasta 5 usuarios a la vez.
- ~~TLS 1.3 en la demo~~ **Decidido (23/10/2026):** `adb reverse tcp:8443 tcp:8443` por el mismo
  cable USB de scrcpy; la app usa `https://localhost:8443` contra Caddy (solo TLS 1.3) de punta a
  punta. El APK debe confiar en el certificado de Caddy (frontend). Cloudflare Tunnel = plan B.
- **Asesor (23/10/2026):** bandeja con sesión + header `X-Asesor-Key` (`ASESOR_CLAVE_B64`), igual
  que el admin. Limitación documentada: clave compartida, no un usuario por asesor.
- **RNF-05:** el ejemplo del documento usa 700 consultas, pero las críticas del set de prueba serían unas
  560 (800 críticas de 1 000, con 70 % en prueba). Calcular el acierto sobre las críticas reales.
- Nombre definitivo del banco, nombre del repositorio y quién es Backend 1 y Backend 2.
