# Backend: Banco Amazónico IA

FastAPI + PostgreSQL (pgvector) + SQLAlchemy 2 async + Alembic. Python 3.12.

## Puesta en marcha (PowerShell, desde la raíz del repositorio)

```powershell
# 1. Base de datos local (PostgreSQL 16 + pgvector) en Docker
docker compose -f infra/docker-compose.yml up -d db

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

## Endpoints mock (capa 1)

Responden sin token y con datos fijos (`app/mocks.py`) para que el frontend avance. Se reemplazan
por la lógica real en las capas 2 a 4. Para probar errores: la clave `000000` y el TOTP `000000`
devuelven 401. En el chat, un mensaje con "bloque" genera una acción pendiente, uno con "asesor"
genera una derivación y cualquier otro responde el saldo.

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
