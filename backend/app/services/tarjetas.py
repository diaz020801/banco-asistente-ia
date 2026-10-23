"""Tarjetas del cliente y su bloqueo (B1-09)."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Cuenta, Tarjeta
from app.schemas.tarjetas import TarjetaSalida
from app.services.errores import ConflictoError, NoEncontradoError


def _de_cliente(id_cliente: uuid.UUID):
    return (
        select(Tarjeta)
        .join(Cuenta, Cuenta.id_cuenta == Tarjeta.id_cuenta)
        .where(
            Cuenta.id_cliente == id_cliente,
            Cuenta.is_active.is_(True),
            Tarjeta.is_active.is_(True),
        )
    )


async def listar_tarjetas(db: AsyncSession, id_cliente: uuid.UUID) -> list[TarjetaSalida]:
    consulta = _de_cliente(id_cliente).order_by(Tarjeta.ultimos4)
    return [TarjetaSalida.model_validate(t) for t in await db.scalars(consulta)]


# Estado actual → estados a los que puede pasar. "bloqueada" es definitivo.
TRANSICIONES = {
    "activa": {"bloqueo_temporal", "bloqueada"},
    "bloqueo_temporal": {"bloqueada"},
    "bloqueada": set(),
}


async def bloquear_tarjeta(
    db: AsyncSession, id_cliente: uuid.UUID, id_tarjeta: uuid.UUID, tipo: str
) -> tuple[Tarjeta, str]:
    """Cambia el estado dentro de la transacción en curso (no hace commit).

    Devuelve la tarjeta y su estado anterior. 404 si no es del cliente, 409 si la transición no
    está permitida.
    """
    tarjeta = await db.scalar(
        _de_cliente(id_cliente).where(Tarjeta.id_tarjeta == id_tarjeta).with_for_update(of=Tarjeta)
    )
    if tarjeta is None:
        raise NoEncontradoError("Tarjeta no encontrada")
    anterior = tarjeta.estado
    if tipo not in TRANSICIONES[anterior]:
        raise ConflictoError(f"La tarjeta ya está en estado {anterior}")
    tarjeta.estado = tipo
    await db.flush()
    return tarjeta, anterior
