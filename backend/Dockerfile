# Backend del Banco Amazónico IA (FastAPI). Lo construye infra/docker-compose.yml.
# Ollama corre FUERA del contenedor (en Windows, con la GPU): se alcanza por host.docker.internal.
FROM python:3.12.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencias primero: la capa se reutiliza mientras requirements.txt no cambie.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
COPY scripts ./scripts
COPY docs_rag ./docs_rag

# Sin privilegios de root.
RUN useradd --create-home --uid 10001 banco && chown -R banco /app
USER banco

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=6 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

# Migraciones al arrancar; --proxy-headers para ver la IP real detrás de Caddy (slowapi, bitácora);
# --no-access-log porque el log de uvicorn escribe la query string (puede traer un CCI): el log
# por petición lo hace app/middleware/trace.py, sin datos personales.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*' --no-access-log"]
