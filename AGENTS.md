# AGENTS.md: guía para el asistente de IA (Codex u otro)

Ayudas a un integrante del equipo que **recibió esta carpeta comprimida** y quiere levantar el
proyecto en su laptop (Windows) para probarlo y hacerle cambios. Síguela en orden. Después de cada
paso **verifica** con el comando indicado antes de seguir, y cuéntale al usuario en pocas palabras
qué hiciste.

El proyecto es **Banco Amazónico**: un banco emulado (sin dinero real) cuyo protagonista es un
asistente con IA. Es el trabajo del curso *Calidad aplicada a los sistemas de información* (UNAMAD).
Entrega: martes 3 de noviembre de 2026.

- **Backend:** Python 3.12, FastAPI, PostgreSQL con pgvector, Redis, Ollama (`llama3.1:8b` y
  `bge-m3`) y Caddy (TLS 1.3), todo con Docker Compose.
- **Frontend:** React, Vite, TypeScript, Tailwind y Capacitor (APK de Android), en `frontend/`.

## 0. Antes de tocar nada

1. **Lee `CLAUDE.md`.** Tiene las reglas, convenciones y decisiones del proyecto; valen igual para
   ti aunque el archivo se llame así. Para el detalle, `docs/estado_backend.md` y
   `docs/estado_frontend.md`.
2. **Reglas que no se rompen** (resumen de CLAUDE.md):
   - La IA no toca el dinero. Saldos, transferencias y bloqueos los hace el backend con reglas y
     plantillas. Lo que cambia datos se confirma con huella o TOTP.
   - Nunca enviar datos personales (DNI, CCI, tarjeta, cuenta, correo, teléfono) al modelo, ni
     escribirlos en logs.
   - Nunca subir `.env`, claves ni keystores al repositorio.
   - El esquema de la base solo cambia con migraciones de Alembic.
   - Las pruebas nunca llaman al LLM real: usan `LLMFalso`.
   - Cada cambio entra con sus pruebas. Cobertura ≥ 80 % en backend y frontend.
3. **Pregúntale al usuario**, antes de instalar nada grande:
   - ¿Tiene una GPU NVIDIA con 8 GB o más? Sin GPU, Ollama funciona en CPU pero el chat tarda mucho;
     entonces conviene el **modo A** (sección 4), sin Ollama.
   - ¿Quiere generar el APK y probar en un celular Android? Eso suma Node, JDK 21 y Android SDK.
   - ¿Tiene acceso al repositorio de GitHub? Es privado (`diaz020801/banco-asistente-ia`, rama
     `develop`); sin invitación, solo tendrá esta carpeta.
4. **Usa PowerShell** (no cmd). En cmd, un `.ps1` se abre en el Bloc de notas en vez de ejecutarse.
   Trabaja siempre desde la raíz del proyecto, salvo que el paso diga otra cosa.

## 1. Qué trae la carpeta y qué no

| Viene en la carpeta | No viene (se genera o se instala aquí) |
|---|---|
| Código de `backend/`, `frontend/`, `infra/`, `qa/`, `docs/` | `backend/.env` con las claves (sección 3) |
| `backend/.env.example` (valores falsos) | `backend/.venv` (entorno de Python) |
| Semilla con las cuentas de prueba | `frontend/node_modules`, `frontend/dist`, builds de Android |
| Migraciones de Alembic y documentos del RAG | La base de datos: aquí empieza vacía |
| | `infra/caddy_root.crt`: lo exporta `demo.ps1` en esta PC |
| | Keystore para firmar el APK (sección 7) |
| | Los modelos de Ollama (unos 6 GB) |

Si la carpeta **sí** trae `backend\.venv` o `frontend\node_modules` copiados de otra PC, bórralos:
tienen rutas de la laptop original y no funcionan aquí.

## 2. Herramientas

Verifica primero; instala solo lo que falte. La instalación necesita PowerShell como
administrador, y el usuario debe reiniciar la PC al terminar.

| Herramienta | Verificar | Instalar |
|---|---|---|
| Python 3.12 | `py -3.12 --version` | `winget install Python.Python.3.12` |
| Docker Desktop | `docker --version` y `docker info` sin error | `winget install Docker.DockerDesktop` (pide WSL: aceptar y reiniciar) |
| Git (opcional) | `git --version` | `winget install Git.Git` |
| Node 22 o más | `node --version` | `winget install OpenJS.NodeJS.LTS` |
| Ollama (modo B) | `ollama --version` | `winget install Ollama.Ollama` |

Después, en una PowerShell normal, permite los scripts del usuario:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

**Docker Desktop tiene que estar abierto** ("Engine running") antes de cualquier comando `docker`.

## 3. El archivo `backend/.env`

Si el usuario recibió un `.env` de un compañero, cópialo en `backend\` y salta al paso 4. Si no,
créalo con claves nuevas:

```powershell
cd backend
Copy-Item .env.example .env
foreach ($n in "CLAVE_CIFRADO_B64","CLAVE_HMAC_B64","JWT_SECRETO_B64","ADMIN_CLAVE_B64","ASESOR_CLAVE_B64") {
    $clave = py -3.12 -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"
    (Get-Content .env) -replace "^$n=.*", "$n=$clave" | Set-Content .env -Encoding utf8
}
cd ..
```

- **Verifica:** `Select-String -Path backend\.env -Pattern "_B64="` muestra 5 líneas sin los
  valores de ejemplo.
- **No muestres las claves** en tus respuestas ni las copies a otro archivo.
- **`ASESOR_CLAVE_B64`** es la clave del panel `/asesor` de la app. Si el usuario la necesita, dile
  dónde está; no la pegues en el chat.

## 4. Levantar el backend

Elige el modo según lo que respondió el usuario en el paso 0.

### Modo A: sin Ollama (rápido, cualquier PC)

El chat responde con reglas y plantillas, y las preguntas informativas reciben un texto fijo. Sirve
para desarrollar el frontend y probar casi todo.

```powershell
docker compose -f infra/docker-compose.yml up -d db redis
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt          # unos minutos (Presidio y spaCy son grandes)
alembic upgrade head
python -m scripts.semilla                    # cuentas de prueba (sección 9)
python -m scripts.cargar_rag                 # documentos del asistente (embeddings falsos)
uvicorn app.main:app --reload --no-access-log
```

- `backend\.env` debe decir `LLM_PROVEEDOR=falso`.
- **Verifica:** <http://127.0.0.1:8000/health> devuelve `{"ok":true}`, y en
  <http://127.0.0.1:8000/docs> está la API.

### Modo B: demo completa con Ollama, Caddy y TLS 1.3 (la que se presenta)

Es como corre en la laptop original. Necesita GPU para que el chat sea rápido.

```powershell
# Una sola vez: modelos de Ollama (Ollama abierto), ~6 GB
ollama pull llama3.1:8b
ollama pull bge-m3
ollama create banco-verde -f infra\ollama\banco-verde.Modelfile
setx OLLAMA_NUM_PARALLEL 4          # luego cerrar y abrir Ollama

# Una sola vez: entorno de Python (demo.ps1 lo usa para la semilla y el RAG)
cd backend; py -3.12 -m venv .venv; .\.venv\Scripts\pip install -r requirements-dev.txt; cd ..

# Cada vez que se prende la PC: abrir Docker Desktop y Ollama, y luego
.\infra\demo.ps1          # la primera vez y cuando cambie el código del backend (construye la imagen)
.\infra\demo.ps1 -SinBuild    # las demás veces (más rápido)
```

- El contenedor del backend aplica las migraciones al arrancar (`alembic upgrade head`); `demo.ps1`
  carga la semilla y el RAG con los embeddings reales.
- **Verifica:** `demo.ps1` termina con líneas `[OK]` en verde; las `[FALTA]` en amarillo dicen qué
  hacer.
- **Verifica también:** `curl.exe -k https://localhost:8443/health` devuelve `{"ok":true}`.
- La línea del celular (`adb reverse`) puede quedar en `[FALTA]` si no hay uno conectado; es normal.

## 5. Comprobar que todo está bien

```powershell
cd backend; .\.venv\Scripts\Activate.ps1
ruff check .
pytest -q                 # ~420 pruebas, cobertura ≥ 80 %; tarda unos 4 min y necesita db y redis
cd ..
```

Las pruebas usan otra base (`DATABASE_URL_PRUEBAS`) y la crean solas: no tocan los datos de la
demo. Si algo falla, revisa la sección 10 antes de cambiar código.

## 6. Frontend en el navegador

```powershell
cd frontend
npm install
npm run dev               # http://localhost:5173 contra el backend en http://127.0.0.1:8000 (modo A)
npm run lint; npm run typecheck; npm test     # lo que hay que correr después de cada cambio
npm run e2e               # Playwright con datos simulados (MSW): no necesita backend
```

- El token de sesión vive solo en memoria (regla RNF-03): **recargar la página vuelve al login**.
  Es intencional, no un error.
- En el navegador, la huella se simula con un botón (solo en desarrollo).

## 7. APK de Android (opcional)

El APK de la laptop original **no sirve aquí**: confía solo en el certificado de Caddy de esa PC. Hay
que compilar uno propio:

1. **JDK 21 portable:** descomprimir un JDK 21 (Temurin) en `~\.jdks\jdk-21...`. No cambies el
   `JAVA_HOME` del sistema; `npm run apk` lo busca ahí, o en la variable `JAVA_HOME_21`.
2. **Android SDK** con la plataforma 36, en `%LOCALAPPDATA%\Android\Sdk`. Lo más simple es instalar
   Android Studio una vez. `adb` debe responder en la terminal.
3. **Keystore propio** para firmar. Sin firma, Android no instala el APK. Va **fuera del
   repositorio**:

   ```powershell
   New-Item -ItemType Directory -Force "$HOME\.banco-amazonico" | Out-Null
   & "$HOME\.jdks\<carpeta-jdk-21>\bin\keytool.exe" -genkeypair -v -keystore "$HOME\.banco-amazonico\banco-amazonico.jks" -alias banco -keyalg RSA -keysize 2048 -validity 10000
   ```

   Luego crea `$HOME\.banco-amazonico\firma.properties` con:

   ```
   storeFile=C:/Users/<usuario>/.banco-amazonico/banco-amazonico.jks
   storePassword=<la que eligió>
   keyAlias=banco
   keyPassword=<la que eligió>
   ```

   No pongas las contraseñas en el chat ni en el repositorio.
4. **Requisito:** haber corrido `.\infra\demo.ps1` (modo B), que exporta `infra\caddy_root.crt`.
5. **Compilar:**
   - **Con el celular por USB** (depuración USB activada y la pantalla desbloqueada):
     `cd frontend; npm run apk -- --instalar`.
   - **Sin cable:** `.\infra\tunel.ps1 -Apk` desde la raíz. Deja el archivo
     `~\.banco-amazonico\banco-amazonico-tunel.apk` para pasar por WhatsApp o Drive. Al terminar,
     cierra el túnel con `.\infra\tunel.ps1 -Cerrar`. La dirección cambia cada vez que se abre:
     hay que recompilar y reinstalar.
6. **Si el celular ya tenía el APK de otra laptop**, Android rechaza instalar encima (firma distinta):
   hay que desinstalar la app primero.

## 8. Cómo conecta el celular

- **Por cable:** `adb reverse tcp:8443 tcp:8443` (lo hace `demo.ps1` o `npm run apk -- --instalar`).
  La app llama a `https://localhost:8443`, que es Caddy en la laptop.
- **Sin cable:** Cloudflare Tunnel, con `infra/tunel.ps1`.
- **En los dos casos la laptop es el servidor:** si se apaga, o si se cierra Docker u Ollama, la app
  muestra "No se pudo cargar el teclado".

## 9. Cuentas de prueba

Las crea `python -m scripts.semilla`. Son datos inventados (solo los nombres del equipo son reales).

| Cliente | Documento | Tarjeta | Clave |
|---|---|---|---|
| Carlos Quispe Mamani | DNI 45678912 | 4557 8912 3456 7890 | 123456 |
| Ana María Rojas Torres | DNI 70123456 | 4557 8955 5512 3456 | 123456 |
| Luis Huamán Ccori | CE 001234567 | 4557 8977 7798 7650 | 123456 |
| Jorge Antonio Diaz Ancco | DNI 72418365 | 4557 8931 4159 2656 | 482915 |
| Mark Anthony Villasante Aracayo | DNI 73529476 | 4557 8916 1803 3980 | 222210 |
| Korven Joshua Pereira Rampas | DNI 74630587 | 4557 8923 5711 1318 | 735164 |
| William Dani Puma Mamani | DNI 75741698 | 4557 8957 7215 6644 | 619283 |

- **Base nueva:** en esta PC la base empieza vacía, así que **ninguna cuenta tiene el TOTP enrolado**.
  El primer ingreso muestra el QR para Google Authenticator. El secreto de Luis que menciona
  `docs/estado_frontend.md` era de la base de la laptop original y aquí no aplica.
- **Bloqueo:** tres claves o códigos errados bloquean la cuenta 30 minutos.
- **Personas reales:** si hace falta agregar a alguien con datos reales, va en
  `backend/scripts/clientes_locales.json`, que está en `.gitignore`. El formato está en el
  `.example.json`.

## 10. Problemas conocidos

| Síntoma | Causa y solución |
|---|---|
| Un `.ps1` se abre en el Bloc de notas | Se escribió en cmd. Usar PowerShell (el prompt empieza con `PS`) o `powershell -File .\infra\demo.ps1` |
| "No se pudo cargar el teclado" en la app | El backend o el `adb reverse` se cayeron (reinicio, cable). `.\infra\demo.ps1 -SinBuild` |
| `docker` da error de conexión | Docker Desktop no está abierto o no terminó de arrancar |
| Las tildes salen mal en la salida de un `.ps1` | El archivo perdió el BOM UTF-8. Guardarlo como "UTF-8 con BOM" (PowerShell 5.1) |
| spaCy no carga (`murmurhash`, `preshed`, `srsly`) | Instalar exactamente lo de `requirements.txt` (tiene esas versiones fijadas) |
| El chat dice "No tengo información oficial" a todo | El RAG se cargó con embeddings falsos en el modo B. `$env:LLM_PROVEEDOR="ollama"; python -m scripts.cargar_rag` |
| `adb install` falla en un Redmi o Xiaomi | Activar "Instalar vía USB" (pide cuenta Mi) y desbloquear la pantalla |
| `gradlew.bat` no se encuentra | Usar `npm run apk` (llama al wrapper con su ruta completa) |
| Vite pierde los estilos | Se cambió de rama con `npm run dev` corriendo. Reiniciar Vite |
| El celular no instala el APK nuevo | Firma distinta a la del instalado. Desinstalar la app y volver a instalar |

## 11. Cómo trabajar los cambios

- **Primero el plan.** Propón el plan y espera la aprobación del usuario antes de escribir código.
  Si dos documentos se contradicen, pregúntale.
- **Ramas y commits:**
  - Una rama por tarea: `feature/BAI-NNN-descripcion`, desde `develop`. Pregunta al usuario el
    siguiente número libre (el último usado fue BAI-106).
  - Commits convencionales: `feat(chat): ... [BAI-NNN]`.
  - No hagas `git push` ni cambies la configuración global de Git sin que el usuario lo pida.
- **Al terminar cada cambio** corre lo de la sección 5 (backend) o
  `npm run lint; npm run typecheck; npm test` (frontend), y resume qué quedó hecho y qué falta.
- **Backend:** el contrato de la API está en `docs/guia_frontend.md` y en la sección 9 de
  `docs/CONTENIDO_BACKEND_BANCO.md`. Si cambias algo del backend que usa la app (un campo, una ruta,
  un error), avísale al usuario.
- **Mediciones:** guarda los resultados (latencia, acierto, p95) en `docs/evidencias/` con la fecha.
  La medición del RNF-05 es `python ..\qa\evaluar_intenciones.py ..\qa\dataset\consultas_prueba_v3.jsonl --llm ollama`,
  desde `backend/`.
- **Regla del RNF-05:** no ajustes el clasificador mirando los sets de prueba (`qa/dataset/consultas_prueba_*.jsonl`):
  solo se usan para medir. Ver `qa/dataset/README.md`.

## 12. Al terminar la puesta en marcha

Dile al usuario, en una lista corta:

- **Modo:** qué modo quedó funcionando (A o B) y en qué direcciones (API, docs, app web).
- **Pruebas:** si pasaron `ruff` y `pytest` (y las del frontend, si se instaló).
- **Pendientes:** lo que quedó sin hacer y por qué (por ejemplo, sin GPU o sin JDK).
- **Rutina diaria:** abrir Docker Desktop (y Ollama en el modo B) y correr `.\infra\demo.ps1 -SinBuild`,
  o los comandos del modo A.
