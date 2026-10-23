"""Registro del celular para la huella (B1-08). Exige sesión Y un código TOTP."""

import base64
import uuid

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Dispositivo
from app.schemas.auth import DispositivoCrear, DispositivoSalida
from app.schemas.comunes import PruebaMFA
from app.seguridad.biometria import generar_clave_dispositivo
from app.seguridad.cifrado import cifrar
from app.services.step_up import verificar_step_up


async def registrar_dispositivo(
    db: AsyncSession, redis: Redis, id_cliente: uuid.UUID, datos: DispositivoCrear
) -> DispositivoSalida:
    """La clave se entrega UNA sola vez; en la base queda cifrada con AES-256-GCM."""
    prueba = PruebaMFA(metodo="totp", codigo_totp=datos.codigo_totp)
    await verificar_step_up(db, redis, id_cliente, prueba, proposito="registro_dispositivo")

    clave_b64 = base64.b64encode(generar_clave_dispositivo()).decode()
    dispositivo = Dispositivo(
        id_cliente=id_cliente, nombre=datos.nombre, clave_dispositivo_cifrada=cifrar(clave_b64)
    )
    db.add(dispositivo)
    await db.commit()
    return DispositivoSalida(
        id_dispositivo=dispositivo.id_dispositivo, clave_dispositivo_b64=clave_b64
    )
