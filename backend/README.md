# Backend: Banco Amazónico IA

FastAPI + PostgreSQL (pgvector) + SQLAlchemy 2 async + Alembic. Python 3.12.

## Puesta en marcha (PowerShell, desde la raíz del repositorio)

```powershell
# 1. PostgreSQL 16 + pgvector y Redis en Docker
docker compose -f infra/docker-compose.yml up -d db redis

# 2. Entorno virtual y dependencias
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# 3. Variables de entorno: copiar y poner claves reales (ver comentarios del archivo)
Copy-Item .env.example .env

# 4. Crear las tablas, cargar los datos de prueba y los documentos del RAG
alembic upgrade head
python -m scripts.semilla
python -m scripts.cargar_rag

# 5. Levantar la API → http://127.0.0.1:8000/docs
#    (--no-access-log: el log de uvicorn escribe la query, que puede traer un CCI)
uvicorn app.main:app --reload --no-access-log
```

## Datos de prueba (ficticios, los carga `scripts/semilla.py`)

| Cliente | Documento | Tarjeta (pasa Luhn) | Clave |
|---|---|---|---|
| Carlos Quispe Mamani | DNI 45678912 | 4557 8912 3456 7890 | 123456 |
| Ana María Rojas Torres | DNI 70123456 | 4557 8955 5512 3456 | 123456 |
| Luis Huamán Ccori | CE 001234567 | 4557 8977 7798 7650 | 123456 |
| Jorge Antonio Diaz Ancco | DNI 72418365 | 4557 8931 4159 2656 | 482915 |
| Mark Anthony Villasante Aracayo | DNI 73529476 | 4557 8916 1803 3980 | 222210 |
| Korven Joshua Pereira Rampas | DNI 74630587 | 4557 8923 5711 1318 | 735164 |
| William Dani Puma Mamani | DNI 75741698 | 4557 8957 7215 6644 | 619283 |
| Denys Alberto Jaramillo Peralta (docente) | DNI 76852709 | 4557 8966 2607 0155 | 590417 |

## Autenticación (capa 2, real)

1. `GET /api/v1/auth/teclado` → `id_teclado` y el orden de los dígitos (sirve una vez, 2 min).
2. `POST /api/v1/auth/login` con documento, tarjeta, `id_teclado` y las **posiciones** tocadas
   (no los dígitos) → `token_mfa` (2 min) y `requiere_enrolar_totp`.
3. Si `requiere_enrolar_totp`: `POST /api/v1/auth/mfa/totp/enrolar` con
   `Authorization: Bearer <token_mfa>` → QR para Google Authenticator.
4. `POST /api/v1/auth/mfa/totp` con el código y el mismo header → `access_token` (15 min).
5. Todas las demás rutas: `Authorization: Bearer <access_token>`. Tras 5 min sin peticiones la
   sesión muere (401) aunque el JWT siga vigente. `POST /api/v1/auth/logout` la cierra.

Errores: 401 credenciales o token, 400 teclado vencido, 403 bloqueado 30 min tras 3 fallos
(clave, TOTP o huella), 409 TOTP ya enrolado, 429 más de 5 intentos por minuto.

### Huella del dispositivo (B1-08)

1. Con sesión: `POST /auth/dispositivos {"nombre", "codigo_totp"}` → `id_dispositivo` y
   `clave_dispositivo_b64` (**se entrega una sola vez**; la app la guarda protegida por la huella).
2. Login: tras `/auth/login`, `POST /auth/biometria/desafio {"id_dispositivo"}` con
   `Bearer <token_mfa>` → `valor`. La app firma `HMAC-SHA256(clave, valor)` en hexadecimal y llama
   a `POST /auth/biometria/verificar {"id_desafio", "firma"}` → `access_token`.
3. Step-up: `POST /auth/biometria/desafio` con `Bearer <access_token>` y la **operación exacta** que
   se confirmará en `operacion`:
   - `{"tipo": "bloqueo", "id_tarjeta", "estado"}`
   - `{"tipo": "transferencia", "id_cuenta_origen", "cci_destino" | "cuenta_destino", "monto", "moneda"}`
   - `{"tipo": "accion", "id_accion"}`

   Luego `step_up = {"metodo": "biometria", "id_desafio", "firma"}`. Si la operación enviada no es
   la misma para la que se pidió el desafío (otro monto, otro destino, otra tarjeta) → 403.
   Cada desafío vence a los 2 min y sirve para un solo intento.

## Core bancario (capa 3, real)

- `GET /cuentas`, `GET /cuentas/{id}/movimientos`, `GET /tarjetas`: solo lo del cliente de la
  sesión. Lo ajeno responde 404, igual que lo inexistente.
- `POST /tarjetas/{id}/bloqueo` y `POST /transferencias` piden **step-up** en el cuerpo
  (`{"metodo": "totp", "codigo_totp": "123456"}`). Código malo → **403** (la sesión sigue viva);
  3 fallos → acceso bloqueado 30 min y todas las sesiones cerradas. También acepta huella (ver
  arriba).
- `POST /transferencias` exige `X-Idempotency-Key`. Clave repetida → **409** con el
  `id_transferencia` original. Solo entre cuentas del banco y en la misma moneda.
- `POST /chat/acciones/{id}/confirmar` ejecuta la acción pendiente (vence a los 5 min).
- Cada respuesta trae `X-Trace-Id`; las operaciones quedan en `bitacora_auditoria` sin datos
  personales.

## Chat con el asistente (capa 4)

`POST /chat/conversaciones/{id}/mensajes` con `{"contenido": "...", "entidades": {...}}` responde
por SSE (`meta`, `token`, `accion`, `derivar`, `done`). Flujo: enmascarado en el servidor →
clasificador (reglas; si no deciden, el modelo) → plantilla con datos reales, acción pendiente,
respuesta del modelo (preguntas de productos) o derivación a un asesor si la confianza es < 0.80.

- `entidades`: valores reales que la app reemplazó por marcadores, p. ej.
  `{"[CCI_1]": "00219314567891203518"}`. Solo `CCI`, `CUENTA` y `TARJETA`; el marcador debe
  aparecer en `contenido`. Nunca llegan al modelo ni se guardan en el historial.
- Transferir o bloquear por chat crea una **acción pendiente**; nada se ejecuta hasta
  `POST /chat/acciones/{id}/confirmar` con huella o TOTP.
- `done` trae `ttft_ms` (primer fragmento) y `latencia_ms` (total) para RNF-01.
- El modelo por defecto es `LLMFalso` (`LLM_PROVEEDOR=falso`). Para usar el modelo real en la
  laptop con GPU:

  ```powershell
  winget install Ollama.Ollama
  ollama pull llama3.1:8b
  # en backend/.env:  LLM_PROVEEDOR=ollama  y  OLLAMA_MODELO=llama3.1:8b
  ```

  Las pruebas (`pytest`) siempre usan `LLMFalso`, aunque el `.env` diga `ollama`.

## Mediciones

```powershell
# RNF-01: latencia con Ollama (levanta su propio uvicorn en el puerto 8077)
python ..\qa\medir_latencia_llm.py --modelos llama3.1:8b llama3.2:3b --n 50 --guardar
# RNF-05: acierto de intenciones (con --llm ollama usa el modelo como respaldo de las reglas)
python ..\qa\evaluar_intenciones.py ..\qa\dataset\consultas_desarrollo.jsonl --llm ollama
```

## RAG: documentos oficiales del banco (RNF-05)

- Documentos ficticios en `backend/docs_rag/` (tarifario, preguntas frecuentes, condiciones).
  Cargarlos (idempotente; se recarga solo si cambian o si cambia el modelo de embeddings):
  `python -m scripts.cargar_rag` (con `LLM_PROVEEDOR=ollama` usa bge-m3).
- Las preguntas informativas se responden **solo** con los 3 fragmentos más cercanos (pgvector)
  y citan la fuente; el evento `done` trae `fuentes`. Si ningún fragmento está a menos de 0,41
  de distancia (calibrado: `python ..\qa\calibrar_rag.py --guardar`), el asistente responde que no
  tiene esa información en vez de inventar. Sin embeddings, tampoco responde el modelo.
- La versión de los documentos entra en la clave de la caché: recargarlos la invalida.

## Latencia con carga: caché semántica (RNF-01)

- **Caché semántica** (`services/ia/cache.py`): respuestas informativas en Redis, similitud
  coseno en la aplicación sobre embeddings `bge-m3` (Ollama, **en CPU**, ~50-70 ms). Acierta con
  similitud ≥ 0,92 **y** los mismos números/unidades/moneda (180 días ≠ 360 días). Nunca guarda lo
  crítico ni preguntas con datos personales. La clave incluye el modelo (el Blue-Green la invalida).
- Se consulta **antes** de clasificar con el LLM. El evento `done` trae `origen`
  (`plantilla`, `cache`, `llm`).
- **Precalentamiento** al iniciar y al activar otro modelo (`PRECALENTAR=true`): carga el modelo y
  cachea 20 preguntas frecuentes, en segundo plano.
- **Ollama:** `setx OLLAMA_NUM_PARALLEL 4` y reiniciar Ollama; `ollama pull bge-m3`.
- **Capacidad medida** (laptop RTX 5060, mezcla de la sección 5: 50 % críticas, 25 % repetidas,
  25 % nuevas, con RAG): p95 de ttft 293 ms con 1 usuario, 657 ms con 5 ✅, 1 750 ms con 10 ❌.
  Evidencia: `python ..\qa\medir_rnf01_mezcla.py --guardar`.

## Enmascarado de datos personales (RNF-02, capa 5)

Todo mensaje pasa por dos motores antes de clasificarse, guardarse o llegar al modelo; basta con
que uno detecte el dato para que se oculte:

1. Expresiones regulares (`services/ia/enmascarado.py`).
2. Microsoft Presidio + spaCy `es_core_news_md` con reconocedores peruanos
   (`services/ia/presidio_peru.py`): DNI (con puntos o espacios y contexto), CCI, tarjeta con
   Luhn (también con puntos), cuenta `193-XXXXXXXX-X-XX`, celular peruano y correo.

Alcance: DNI, CCI, tarjeta, cuenta, correo y teléfono. Los nombres de personas no se enmascaran.
Costo: ~5 ms por mensaje (spaCy se carga una vez al iniciar). `ENMASCARADO_PRESIDIO=false` lo
desactiva solo para depurar. Evidencia: `pytest tests/rnf/test_rnf02_pii.py -s` (0 de 391 datos;
sin Presidio se filtraba el 16,4 %).

## Blue-Green del modelo (RNF-04)

- Azul = `llama3.1:8b`, verde = `banco-verde` (mismo modelo base, otro Modelfile:
  `infra/ollama/banco-verde.Modelfile`). Comparten un proceso de Ollama: sin VRAM extra.
  Crear el verde: `ollama create banco-verde -f ..\infra\ollama\banco-verde.Modelfile`.
- `GET /admin/modelos` y `POST /admin/modelos/{id}/activar` exigen sesión **y** el header
  `X-Admin-Key` con el valor de `ADMIN_CLAVE_B64` (sin configurarla, `/admin` queda cerrado).
  Limitación del banco emulado: es una clave compartida, no un rol por usuario.
- Activar corre una prueba de humo contra el modelo destino (si falla: 503 y no cambia nada).
  Las conversaciones en curso terminan con su modelo; las nuevas usan el activo. Volver al azul
  es la misma llamada. El evento `meta` del chat indica qué modelo respondió.
- Evidencia: `python ..\qa\medir_rnf04_bluegreen.py --guardar`.

## Asesor humano (B2-12)

Cuando la confianza es < 0,80 la conversación se deriva y deja de pasar por la IA. Rutas con
sesión **y** header `X-Asesor-Key` (`ASESOR_CLAVE_B64`; limitación: clave compartida):

- `GET /asesor/derivaciones[?estado=pendiente|atendida|cerrada]`: sin filtro, las abiertas, con
  el historial **enmascarado** de cada conversación.
- `POST /asesor/derivaciones/{id}/mensajes`: el cliente lo ve en `GET /chat/conversaciones/{id}`
  (también se enmascara lo que escribe el asesor).
- `POST /asesor/derivaciones/{id}/cerrar` (**nuevo**, no estaba en la sección 9): la conversación
  vuelve al asistente. 409 si ya estaba cerrada.

Ya no queda ningún endpoint mock.

Los montos (`saldo`, `monto`) viajan como **texto** (`"4850.75"`), no como número, para no perder
centavos por redondeo de `float`.

## Demo completa con Docker y TLS 1.3 (RNF-02)

```powershell
# Ollama en Windows con la GPU (ícono de la bandeja) y bge-m3/llama3.1:8b descargados.
docker compose -f infra/docker-compose.yml up -d --build    # db, redis, backend y Caddy
docker exec banco_backend python -m scripts.semilla          # datos de prueba (una vez)
docker exec banco_backend python -m scripts.cargar_rag       # documentos del RAG (una vez)
# API: https://localhost:8443/api/v1/...  (solo TLS 1.3; el backend no publica otro puerto)
python ..\qa\probar_tls.py --guardar                         # evidencia de TLS 1.3
```

- **Celular por USB** (decidido el 23/10/2026): con el mismo cable de scrcpy,
  `adb reverse tcp:8443 tcp:8443`. La app usa `https://localhost:8443`, así el TLS 1.3 de Caddy
  llega de punta a punta hasta el celular.
- **El APK debe confiar en la CA local de Caddy** (tarea del frontend): exportarla con
  `docker cp banco_caddy:/data/caddy/pki/authorities/local/root.crt caddy_root.crt` e incluirla en
  `network_security_config.xml` de Android (`<certificates src="@raw/caddy_root"/>`). La CA se
  guarda en el volumen `caddy_datos`: si se borra el volumen, hay que exportarla de nuevo.
- Plan B: Cloudflare Tunnel (el TLS termina en Cloudflare; hay que explicarlo en el informe).

## Calidad (la misma puerta que el CI, sección 13.3)

```powershell
ruff check . ..\qa
ruff format --check . ..\qa
xenon --max-absolute B --max-modules A --max-average A app scripts   # complejidad ≤ 10
bandit -r app scripts --severity-level medium -q
pip-audit -r requirements.txt
pytest                                                                # cobertura ≥ 80 %
```

Logs: JSON por línea con `trace_id`, una línea por petición (ruta sin query, IP como HMAC) y
eventos de chat y autenticación, **sin datos personales** (`app/logs.py`;
prueba: `tests/rnf/test_rnf02_logs.py`).

`pytest` usa la base `banco_pruebas` (variable `DATABASE_URL_PRUEBAS`), la crea si no existe y la
deja vacía al terminar. Nunca toca la base de desarrollo ni Supabase.
