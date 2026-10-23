"""Teclado numérico aleatorio generado por el servidor (RNF-03).

El cliente envía las POSICIONES que tocó, no los dígitos: la clave nunca viaja como tal.
Cada teclado sirve para un solo intento y vence a los pocos minutos.
"""

import secrets
import uuid

from redis.asyncio import Redis

from app.config import get_settings

PREFIJO = "teclado:"


async def crear_teclado(redis: Redis) -> tuple[uuid.UUID, list[int]]:
    digitos = list(range(10))
    secrets.SystemRandom().shuffle(digitos)
    id_teclado = uuid.uuid4()
    orden = "".join(map(str, digitos))
    await redis.set(f"{PREFIJO}{id_teclado}", orden, ex=get_settings().vida_teclado_s)
    return id_teclado, digitos


async def traducir_posiciones(
    redis: Redis, id_teclado: uuid.UUID, posiciones: list[int]
) -> str | None:
    """Devuelve la clave en dígitos, o None si el teclado no existe, venció o ya se usó."""
    orden = await redis.getdel(f"{PREFIJO}{id_teclado}")
    if orden is None:
        return None
    return "".join(orden[posicion] for posicion in posiciones)
