# Guía: correr el backend en tu laptop (para desarrollar el frontend)

Para el integrante que hace el frontend. Al final tendrás la API del banco funcionando en
`http://127.0.0.1:8000`, con datos de prueba, para que la app de React se conecte. Todo en
**PowerShell en Windows**. Tiempo: ~30 minutos la primera vez (casi todo es instalar).

**No necesitas GPU ni Ollama.** Sin Ollama el backend usa un modelo de IA "falso" que responde
siempre lo mismo: el chat funciona igual (eventos, saldos reales, acciones, derivación al asesor),
que es lo que necesita el frontend.

## 1. Instalar las herramientas (una sola vez)

PowerShell **como administrador** y reinicia la PC al terminar:

```powershell
winget install Git.Git
winget install Python.Python.3.12
winget install Docker.DockerDesktop
```

Después del reinicio abre **Docker Desktop** y espera a que diga *Engine running* (la primera vez
puede pedir instalar o actualizar WSL: acepta y reinicia otra vez).

En una PowerShell normal, permite los scripts para tu usuario (lo pide Python y también Claude Code):

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned    # responde S
```

## 2. Conseguir el proyecto

**Opción A (recomendada): clonar de GitHub.** Pide que te inviten al repositorio (necesitas cuenta
de GitHub) y acepta la invitación que llega al correo. Así recibes los cambios con `git pull`.

```powershell
cd $HOME\Documents
git clone https://github.com/diaz020801/banco-asistente-ia.git
cd banco-asistente-ia
git checkout develop
```

**Opción B: te pasan la carpeta** (zip por Drive o USB). Debe venir **sin** `backend\.venv`
(pesa ~430 MB y no funciona en otra PC: tiene rutas de la laptop original). Descomprímela en
`Documents\banco-asistente-ia`. Si trae la carpeta `.git`, igual puedes hacer `git pull` más tarde.

## 3. El archivo `.env` (claves del backend)

El `.env` va en `backend\.env` y **nunca se sube a GitHub** (ya está en `.gitignore`).

- **Lo más fácil:** pide el `.env` a quien ya tiene el backend funcionando y cópialo en `backend\`.
- **O créalo tú** con claves nuevas:

```powershell
cd backend
Copy-Item .env.example .env
foreach ($n in "CLAVE_CIFRADO_B64","CLAVE_HMAC_B64","JWT_SECRETO_B64","ADMIN_CLAVE_B64","ASESOR_CLAVE_B64") {
    $clave = py -3.12 -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"
    (Get-Content .env) -replace "^$n=.*", "$n=$clave" | Set-Content .env -Encoding utf8
}
cd ..
```

Revisa que en el `.env` diga `LLM_PROVEEDOR=falso` (sin Ollama).

## 4. Preparar el backend (una sola vez)

Desde la carpeta del proyecto:

```powershell
# Base de datos (PostgreSQL + pgvector) y Redis en Docker
docker compose -f infra/docker-compose.yml up -d db redis

# Entorno de Python y dependencias (tarda unos minutos)
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# Tablas, datos de prueba y documentos del asistente
alembic upgrade head
python -m scripts.semilla
python -m scripts.cargar_rag
```

Comprobación opcional (~3 min; debe terminar en `passed` sin `failed`): `pytest -q`

## 5. Levantar la API (cada vez que trabajes)

1. Abre **Docker Desktop** y espera *Engine running*.
2. En PowerShell, desde la carpeta del proyecto:

```powershell
docker compose -f infra/docker-compose.yml up -d db redis
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --no-access-log
```

3. Abre <http://127.0.0.1:8000/docs>: ahí están todas las rutas y se pueden probar a mano.

Para apagar: `Ctrl + C` en la terminal de uvicorn. Docker puede quedar prendido.

## 6. Conectar la app de React

- URL base en desarrollo: `http://127.0.0.1:8000/api/v1` (la app de Vite corre en
  `http://localhost:5173`, que ya está permitida por CORS).
- Cómo es cada ruta, el login con teclado aleatorio, la huella, el chat por SSE y los errores:
  **`docs/guia_frontend.md`**. Las pantallas de referencia: `docs/stitch_asistente_virtual_bancario_ia/`.
- Para el APK en el celular se usa otra URL (`https://localhost:8443`, con Caddy y TLS 1.3); eso se
  arma al final en la laptop de la demo (`infra\demo.ps1`, sección 7 de `guia_frontend.md`).

**Clientes de prueba** (cargados por la semilla; todo es ficticio):

| Cliente | Documento | Tarjeta | Clave |
|---|---|---|---|
| Carlos Quispe Mamani | DNI 45678912 | 4557 8912 3456 7890 | 123456 |
| Ana María Rojas Torres | DNI 70123456 | 4557 8955 5512 3456 | 123456 |
| Luis Huamán Ccori | CE 001234567 | 4557 8977 7798 7650 | 123456 |
| Jorge Antonio Diaz Ancco | DNI 72418365 | 4557 8931 4159 2656 | 482915 |
| Mark Anthony Villasante Aracayo | DNI 73529476 | 4557 8916 1803 3980 | 222210 |
| Korven Joshua Pereira Rampas | DNI 74630587 | 4557 8923 5711 1318 | 735164 |
| William Dani Puma Mamani | DNI 75741698 | 4557 8957 7215 6644 | 619283 |
| Denys Alberto Jaramillo Peralta (docente) | DNI 76852709 | 4557 8966 2607 0155 | 590417 |

El primer login de cada cliente pide **enrolar el TOTP**: la API devuelve un QR que se escanea con
Google Authenticator (o similar) en tu celular; desde ahí el código de 6 dígitos sale de esa app.

## 7. Si algo falla

| Síntoma | Solución |
|---|---|
| `claude` o `Activate.ps1` "no se puede cargar… ejecución de scripts deshabilitada" | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y abre otra terminal |
| `docker` no responde o "cannot connect to the Docker daemon" | Abrir Docker Desktop y esperar *Engine running* |
| Error de puerto 5432 o 6379 ocupado | Tienes otro PostgreSQL o Redis instalado: detén ese servicio o cámbialo de puerto |
| `alembic` o `uvicorn` "no se reconoce" | Falta activar el entorno: `.\.venv\Scripts\Activate.ps1` dentro de `backend` |
| La API responde 401 a todo | La sesión vence a los 5 min sin actividad (es un requisito, RNF-03): volver a iniciar sesión |
| La API responde 429 en el login | Más de 5 intentos por minuto: esperar un minuto |
| Tres claves erradas | La cuenta de prueba queda bloqueada 30 min (RNF-03, es a propósito): espera o entra con otro de los tres clientes |
| Cambió el backend (después de `git pull`) | `pip install -r requirements-dev.txt` y `alembic upgrade head` |

## 8. Cómo trabajar el frontend en el repositorio

- El frontend va en la carpeta **`frontend/`** en la raíz del repositorio (junto a `backend/`, no
  dentro). El `.gitignore` ya ignora `node_modules/`, `dist/` y los APK.
- Trabaja en una rama propia, por ejemplo `feature/BAI-1xx-frontend`, y sube con `git push`; se
  integra a `develop` con un Pull Request.
- Si necesitas algo del backend (un campo, una ruta, un error distinto), avisa en vez de cambiarlo:
  el backend tiene 379 pruebas y un CI que revisan el contrato.
