"""Motor async de SQLAlchemy y la dependencia get_db."""

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings

_ajustes = get_settings()
motor = create_async_engine(
    _ajustes.database_url,
    pool_pre_ping=True,
    connect_args={"statement_cache_size": _ajustes.db_statement_cache_size},
)
SesionLocal = async_sessionmaker(motor, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SesionLocal() as sesion:
        yield sesion
