"""Segundo factor TOTP: enrolamiento con QR y verificación (RNF-03).

El secreto recién generado queda PENDIENTE en Redis (cifrado) y solo pasa a la base cuando el
cliente demuestra que lo cargó en su app validando un primer código.
"""

import base64
import uuid

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Cliente, Credencial
from app.schemas.auth import EnrolamientoTotpSalida
from app.seguridad import totp
from app.seguridad.cifrado import cifrar, descifrar
from app.services import biometria
from app.services.auth import (
    AutenticacionError,
    registrar_exito,
    registrar_fallo,
    verificar_no_bloqueada,
)

MENSAJE_CODIGO = "Código incorrecto"
MENSAJE_HUELLA = "Confirmación con huella no válida"


class TotpYaEnroladoError(AutenticacionError):
    status_code = 409

    def __init__(self) -> None:
        super().__init__("El cliente ya tiene un TOTP enrolado")


class TotpNoEnroladoError(AutenticacionError):
    status_code = 400

    def __init__(self) -> None:
        super().__init__("Primero enrole el TOTP con /auth/mfa/totp/enrolar")


def _clave_pendiente(id_cliente: uuid.UUID) -> str:
    return f"totp_pendiente:{id_cliente}"


def _clave_ultimo_paso(id_cliente: uuid.UUID) -> str:
    return f"totp_ultimo:{id_cliente}"


async def _credencial(db: AsyncSession, id_cliente: uuid.UUID) -> Credencial:
    consulta = select(Credencial).where(Credencial.id_cliente == id_cliente).with_for_update()
    return await db.scalar(consulta)


async def enrolar(db: AsyncSession, redis: Redis, id_cliente: uuid.UUID) -> EnrolamientoTotpSalida:
    credencial = await _credencial(db, id_cliente)
    verificar_no_bloqueada(credencial)
    if credencial.totp_secreto_cifrado is not None:
        raise TotpYaEnroladoError()

    nombres = await db.scalar(select(Cliente.nombres).where(Cliente.id_cliente == id_cliente))
    secreto = totp.generar_secreto()
    cifrado = base64.b64encode(cifrar(secreto)).decode()
    vida = get_settings().vida_totp_pendiente_s
    await redis.set(_clave_pendiente(id_cliente), cifrado, ex=vida)
    await db.rollback()  # libera el FOR UPDATE: no se modificó nada

    uri = totp.uri_enrolamiento(secreto, nombres)
    return EnrolamientoTotpSalida(otpauth_uri=uri, qr_png_base64=totp.qr_png_base64(uri))


async def _secreto(redis: Redis, credencial: Credencial) -> tuple[str, bool]:
    """Secreto vigente y si viene de un enrolamiento pendiente."""
    if credencial.totp_secreto_cifrado is not None:
        return descifrar(credencial.totp_secreto_cifrado), False
    pendiente = await redis.get(_clave_pendiente(credencial.id_cliente))
    if pendiente is None:
        raise TotpNoEnroladoError()
    return descifrar(base64.b64decode(pendiente)), True


async def verificar_biometria(
    db: AsyncSession, id_cliente: uuid.UUID, id_desafio: uuid.UUID, firma: str, proposito: str
) -> None:
    """Firma de huella. Las firmas malas cuentan para el mismo bloqueo de 3 intentos que el TOTP."""
    credencial = await _credencial(db, id_cliente)
    verificar_no_bloqueada(credencial)
    if not await biometria.verificar_desafio(db, id_cliente, id_desafio, firma, proposito):
        await registrar_fallo(db, credencial, MENSAJE_HUELLA)
    await registrar_exito(db, credencial)


async def verificar(db: AsyncSession, redis: Redis, id_cliente: uuid.UUID, codigo: str) -> None:
    """Valida el código. Los códigos malos cuentan para el bloqueo de 3 intentos."""
    credencial = await _credencial(db, id_cliente)
    verificar_no_bloqueada(credencial)
    secreto, es_pendiente = await _secreto(redis, credencial)

    ultimo = await redis.get(_clave_ultimo_paso(id_cliente))
    paso = totp.verificar_codigo(secreto, codigo, int(ultimo) if ultimo else None)
    if paso is None:
        await registrar_fallo(db, credencial, MENSAJE_CODIGO)

    await redis.set(_clave_ultimo_paso(id_cliente), paso, ex=totp.INTERVALO_S * 4)
    if es_pendiente:
        credencial.totp_secreto_cifrado = cifrar(secreto)
        await redis.delete(_clave_pendiente(id_cliente))
    await registrar_exito(db, credencial)
