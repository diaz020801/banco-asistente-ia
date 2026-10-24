# Banco Amazónico: asistente virtual bancario con IA

Proyecto del curso **Calidad aplicada a los sistemas de información** (UNAMAD, Ingeniería de Sistemas e
Informática). Entrega: **martes 3 de noviembre de 2026**.

Es un banco **emulado** (datos de prueba, sin dinero real) cuyo protagonista es un **asistente con IA**
que debe cumplir los 5 requisitos no funcionales (RNF) de nuestra exposición. Cada RNF necesita una
**prueba automática que produzca un número**; esos números son la evidencia que se entrega.

## Documentos (léelos antes de planear)

| Archivo | Para qué sirve |
|---|---|
| `docs/estado_backend.md` | **Traspaso (24/10/2026):** qué está hecho, resultados de los 5 RNF, cómo levantar todo y cómo retomar RNF-05. Leerlo al empezar una sesión nueva |
| `docs/especificacion_rnf.md` | **La especificación.** Los 5 RNF, el trade-off y la propuesta técnica. Si algo choca con otro documento, manda este |
| `docs/CONTENIDO_BACKEND_BANCO.md` | Plan completo: flujo del chat, cómo se mide cada RNF, tecnologías, modelo de datos (sección 8), endpoints (sección 9), tareas y cronograma |
| `docs/teoria_backend.md` | Orden de trabajo del backend (de un proyecto anterior). Ajustes en la sección 13.1 de CONTENIDO_BACKEND_BANCO.md |
| `docs/stitch_asistente_virtual_bancario_ia/` | Pantallas de referencia del frontend (`screen.png`, `code.html`) y `DESIGN.md`. Solo para el frontend y para entender qué pide cada pantalla al backend |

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
- Frontend (otra persona del equipo): React + Vite + TypeScript + Tailwind + Capacitor (APK Android).
- Mi trabajo en este repositorio es el **backend** (`backend/`). Mantén el contrato de la API de la
  sección 9 de CONTENIDO_BACKEND_BANCO.md para que el frontend del equipo funcione con él.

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

## Forma de trabajo

- **Plan primero.** Antes de escribir código, propón el plan de la fase y espera mi aprobación.
- Una fase o tarea a la vez. Al terminar: corre ruff y pytest, y resume en pocas líneas qué quedó hecho,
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
