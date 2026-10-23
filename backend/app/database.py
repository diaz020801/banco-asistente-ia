"""Motor async de SQLAlchemy y la dependencia get_db."""

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings

motor = create_async_engine(
    get_settings().database_url,
    pool_pre_ping=True,
    # Supabase con pooler en modo transacción no soporta prepared statements cacheados.
    connect_args={"statement_cache_size": 0},
)
SesionLocal = async_sessionmaker(motor, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SesionLocal() as sesion:
        yield sesion
