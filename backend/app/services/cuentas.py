"""Cuentas y movimientos del cliente. Interfaz que también usa el asistente (sección 11).

Toda función recibe el `id_cliente` de la sesión: nunca se lee una cuenta sin verificar su dueño.
"""

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Cuenta, Movimiento
from app.schemas.cuentas import CuentaSalida, MovimientoSalida
from app.services.errores import NoEncontradoError


async def obtener_cuentas(db: AsyncSession, id_cliente: uuid.UUID) -> list[CuentaSalida]:
    consulta = (
        select(Cuenta)
        .where(Cuenta.id_cliente == id_cliente, Cuenta.is_active.is_(True))
        .order_by(Cuenta.moneda, Cuenta.numero)  # PEN primero, luego USD
    )
    return [CuentaSalida.model_validate(c) for c in await db.scalars(consulta)]


async def cuenta_del_cliente(
    db: AsyncSession, id_cliente: uuid.UUID, id_cuenta: uuid.UUID
) -> Cuenta:
    cuenta = await db.scalar(
        select(Cuenta).where(
            Cuenta.id_cuenta == id_cuenta,
            Cuenta.id_cliente == id_cliente,
            Cuenta.is_active.is_(True),
        )
    )
    if cuenta is None:
        raise NoEncontradoError("Cuenta no encontrada")
    return cuenta


async def obtener_movimientos(
    db: AsyncSession,
    id_cliente: uuid.UUID,
    id_cuenta: uuid.UUID,
    limite: int,
    desde: datetime | None = None,
) -> list[MovimientoSalida]:
    """Del más reciente al más antiguo. 404 si la cuenta no es del cliente."""
    await cuenta_del_cliente(db, id_cliente, id_cuenta)
    consulta = select(Movimiento).where(Movimiento.id_cuenta == id_cuenta)
    if desde is not None:
        consulta = consulta.where(Movimiento.created_at >= desde)
    consulta = consulta.order_by(Movimiento.created_at.desc()).limit(limite)
    return [MovimientoSalida.model_validate(m) for m in await db.scalars(consulta)]
