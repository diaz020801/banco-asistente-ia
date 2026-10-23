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

# 4. Crear las tablas y cargar los datos de prueba
alembic upgrade head
python -m scripts.semilla

# 5. Levantar la API → http://127.0.0.1:8000/docs
uvicorn app.main:app --reload
```

## Datos de prueba (ficticios, los carga `scripts/semilla.py`)

| Cliente | Documento | Tarjeta (pasa Luhn) | Clave |
|---|---|---|---|
| Carlos Quispe Mamani | DNI 45678912 | 4557 8912 3456 7890 | 123456 |
| Ana María Rojas Torres | DNI 70123456 | 4557 8955 5512 3456 | 123456 |
| Luis Huamán Ccori | CE 001234567 | 4557 8977 7798 7650 | 123456 |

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
(clave o TOTP), 409 TOTP ya enrolado, 429 más de 5 intentos por minuto.

## Endpoints mock

Cuentas, tarjetas, transferencias, chat, asesor, admin, `dispositivos` y `biometria/*` aún
devuelven datos fijos (`app/mocks.py`), pero **todos menos `biometria/*` exigen sesión**. En el
chat, un mensaje con "bloque" genera una acción pendiente, uno con "asesor" genera una derivación
y cualquier otro responde el saldo.

Los montos (`saldo`, `monto`) viajan como **texto** (`"4850.75"`), no como número, para no perder
centavos por redondeo de `float`.

## Calidad

```powershell
ruff check .
ruff format --check .
pytest
```

`pytest` usa la base `banco_pruebas` (variable `DATABASE_URL_PRUEBAS`), la crea si no existe y la
deja vacía al terminar. Nunca toca la base de desarrollo ni Supabase.
