"""Creación de sesiones tras el MFA (RNF-03).

Una sesión es: un JWT de vida corta + una fila en `sesion` + una clave de actividad en Redis
que vence a los 5 minutos sin peticiones.
"""

import uuid
from datetime import UTC, datetime

from redis.asyncio import Redis
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Sesion
from app.seguridad.tokens import TokenEmitido, emitir_token

PREFIJO_ACTIVIDAD = "actividad:"


def clave_actividad(jti: str) -> str:
    return f"{PREFIJO_ACTIVIDAD}{jti}"


async def crear_sesion(
    db: AsyncSession, redis: Redis, id_cliente: uuid.UUID, metodo_mfa: str
) -> TokenEmitido:
    ajustes = get_settings()
    emitido = emitir_token(id_cliente, "sesion", ajustes.vida_token_s, mfa=metodo_mfa)
    db.add(
        Sesion(
            id_cliente=id_cliente,
            jti=emitido.jti,
            metodo_mfa=metodo_mfa,
            ultimo_uso=datetime.now(UTC),
            expira_en=emitido.expira_en,
        )
    )
    await db.commit()
    await redis.set(clave_actividad(emitido.jti), "1", ex=ajustes.inactividad_s)
    return emitido


async def revocar_sesiones_del_cliente(
    db: AsyncSession, redis: Redis, id_cliente: uuid.UUID
) -> None:
    """Cierra todas las sesiones activas del cliente (por ejemplo, al bloquearse su acceso)."""
    jtis = list(
        await db.scalars(
            select(Sesion.jti).where(Sesion.id_cliente == id_cliente, Sesion.revocada.is_(False))
        )
    )
    if jtis:
        await redis.delete(*(clave_actividad(jti) for jti in jtis))
    await db.execute(
        update(Sesion)
        .where(Sesion.jti.in_(jtis))
        .values(revocada=True, ultimo_uso=datetime.now(UTC))
    )
    await db.commit()


async def cerrar_sesion(db: AsyncSession, redis: Redis, jti: str) -> None:
    await redis.delete(clave_actividad(jti))
    await db.execute(
        update(Sesion).where(Sesion.jti == jti).values(revocada=True, ultimo_uso=datetime.now(UTC))
    )
    await db.commit()
