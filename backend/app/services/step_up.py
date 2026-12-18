"""Step-up: segunda confirmación (TOTP o huella) antes de cualquier operación que cambia datos.

Un código malo responde 403, no 401: la sesión sigue viva, lo rechazado es la operación.
Los fallos cuentan para el bloqueo de 3 intentos; al bloquearse se cierran todas las sesiones del
cliente, porque quien tenga la sesión robada no debe seguir dentro.
"""

import uuid

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.comunes import PruebaMFA
from app.services import mfa
from app.services.auth import AutenticacionError, CredencialesInvalidasError, CuentaBloqueadaError
from app.services.sesiones import revocar_sesiones_del_cliente


class StepUpRechazadoError(AutenticacionError):
    status_code = 403


async def verificar_step_up(
    db: AsyncSession, redis: Redis, id_cliente: uuid.UUID, prueba: PruebaMFA, proposito: str
) -> None:
    """`proposito` es el que calcula el servidor a partir de la operación REAL recibida; con huella,
    el desafío firmado tiene que haberse pedido exactamente para eso."""
    try:
        if prueba.metodo == "biometria":
            await mfa.verificar_biometria(
                db, id_cliente, prueba.id_desafio, prueba.firma, proposito
            )
        else:
            await mfa.verificar(db, redis, id_cliente, prueba.codigo_totp)
    except CuentaBloqueadaError:
        await revocar_sesiones_del_cliente(db, redis, id_cliente)
        raise
    except CredencialesInvalidasError as error:
        raise StepUpRechazadoError(error.mensaje) from error
