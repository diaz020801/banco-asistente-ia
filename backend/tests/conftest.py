"""Configuración común de las pruebas.

Las variables de entorno se fijan ANTES de importar la app: las pruebas nunca usan la base de
desarrollo ni las claves del .env. La base de pruebas se crea si no existe y se migra con Alembic.
"""

import asyncio
import base64
import os
from collections.abc import AsyncIterator
from pathlib import Path

URL_PRUEBAS = os.environ.get(
    "DATABASE_URL_PRUEBAS",
    "postgresql+asyncpg://banco:banco_local@localhost:5432/banco_pruebas",
)
os.environ["DATABASE_URL"] = URL_PRUEBAS
os.environ["CLAVE_CIFRADO_B64"] = base64.b64encode(b"c" * 32).decode()
os.environ["CLAVE_HMAC_B64"] = base64.b64encode(b"h" * 32).decode()
os.environ["JWT_SECRETO_B64"] = base64.b64encode(b"j" * 32).decode()
CLAVE_ADMIN_PRUEBAS = base64.b64encode(b"a" * 32).decode()
os.environ["ADMIN_CLAVE_B64"] = CLAVE_ADMIN_PRUEBAS
CLAVE_ASESOR_PRUEBAS = base64.b64encode(b"s" * 32).decode()
os.environ["ASESOR_CLAVE_B64"] = CLAVE_ASESOR_PRUEBAS
os.environ["REDIS_URL"] = os.environ.get("REDIS_URL_PRUEBAS", "redis://localhost:6379/15")
os.environ["CORS_ORIGENES"] = "http://localhost:5173,https://localhost"
os.environ["LLM_PROVEEDOR"] = "falso"  # las pruebas NUNCA llaman al LLM real (CLAUDE.md)
os.environ["PRECALENTAR"] = "false"  # sin tareas en segundo plano; se prueba de forma explícita
# EmbeddingsFalso (bolsa de palabras) tiene otra escala de distancias que bge-m3 (calibrado en
# 0,41): en pruebas se acepta casi cualquier fragmento; las pruebas de "sin información" lo bajan.
os.environ["RAG_DISTANCIA_MAXIMA"] = "0.95"

import asyncpg  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import select, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine  # noqa: E402

from app.models import Base  # noqa: E402

RAIZ_BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True, scope="session")
def argon2_rapido_en_pruebas():
    """Argon2 con costo mínimo SOLO en pytest: el algoritmo es el mismo, pero la semilla de cada
    prueba no tarda segundos. La app usa los parámetros recomendados de pwdlib."""
    from pwdlib import PasswordHash
    from pwdlib.hashers.argon2 import Argon2Hasher

    from app.seguridad import claves

    original = claves._hasher
    claves._hasher = PasswordHash((Argon2Hasher(time_cost=1, memory_cost=1024, parallelism=1),))
    yield
    claves._hasher = original


def config_alembic() -> Config:
    config = Config(str(RAIZ_BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(RAIZ_BACKEND / "alembic"))
    config.attributes["url"] = URL_PRUEBAS
    return config


async def crear_base_si_no_existe() -> None:
    url = make_url(URL_PRUEBAS)
    conexion = await asyncpg.connect(
        user=url.username, password=url.password, host=url.host, port=url.port, database="postgres"
    )
    try:
        existe = await conexion.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", url.database
        )
        if not existe:
            await conexion.execute(f'CREATE DATABASE "{url.database}"')
    finally:
        await conexion.close()


@pytest.fixture(scope="session")
async def motor_pruebas() -> AsyncIterator:
    await crear_base_si_no_existe()
    config = config_alembic()
    # Alembic corre su propio event loop: se ejecuta en otro hilo.
    await asyncio.to_thread(command.downgrade, config, "base")
    await asyncio.to_thread(command.upgrade, config, "head")
    motor = create_async_engine(URL_PRUEBAS)
    yield motor
    await motor.dispose()


@pytest.fixture
async def sesion(motor_pruebas) -> AsyncIterator[AsyncSession]:
    """Sesión limpia: al terminar la prueba se vacían todas las tablas."""
    fabrica = async_sessionmaker(motor_pruebas, expire_on_commit=False)
    async with fabrica() as sesion:
        yield sesion
    tablas = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    async with motor_pruebas.begin() as conexion:
        await conexion.execute(text(f"TRUNCATE {tablas} CASCADE"))


@pytest.fixture
async def redis_pruebas() -> AsyncIterator:
    """Redis de pruebas (base 15) vacío antes y después de cada prueba."""
    from app.redis_cliente import get_redis

    redis = get_redis()
    await redis.flushdb()
    yield redis
    await redis.flushdb()


@pytest.fixture
async def cliente_http(redis_pruebas) -> AsyncIterator[AsyncClient]:
    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://prueba") as cliente:
        yield cliente


@pytest.fixture
async def token_sesion(sesion, redis_pruebas) -> str:
    """Banco sembrado + sesión válida de Carlos creada directamente (sin pasar por el TOTP)."""
    from app.models import Cliente
    from app.services.ia.embeddings import EmbeddingsFalso
    from app.services.ia.rag import cargar_documentos
    from app.services.sesiones import crear_sesion
    from scripts.semilla import sembrar

    await sembrar(sesion)
    await cargar_documentos(sesion, EmbeddingsFalso())  # RAG con los documentos reales del banco
    id_carlos = await sesion.scalar(select(Cliente.id_cliente).where(Cliente.nombres == "Carlos"))
    return (await crear_sesion(sesion, redis_pruebas, id_carlos, "totp")).token


SECRETO_TOTP_PRUEBAS = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"


@pytest.fixture
async def totp_carlos(sesion, token_sesion) -> str:
    """Carlos con TOTP enrolado (secreto conocido) para confirmar operaciones con step-up."""
    from sqlalchemy import update

    from app.models import Cliente, Credencial
    from app.seguridad.cifrado import cifrar

    id_carlos = select(Cliente.id_cliente).where(Cliente.nombres == "Carlos").scalar_subquery()
    await sesion.execute(
        update(Credencial)
        .where(Credencial.id_cliente == id_carlos)
        .values(totp_secreto_cifrado=cifrar(SECRETO_TOTP_PRUEBAS))
    )
    await sesion.commit()
    return SECRETO_TOTP_PRUEBAS


@pytest.fixture
async def cliente_con_sesion(cliente_http, token_sesion) -> AsyncClient:
    cliente_http.headers["Authorization"] = f"Bearer {token_sesion}"
    return cliente_http
