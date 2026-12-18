"""Lógica de autenticación: clave + tarjeta, intentos fallidos y bloqueo (RNF-03).

Para no revelar qué clientes existen, documento inexistente, tarjeta ajena y clave mala responden
igual (401), y si el cliente no existe se verifica Argon2 contra un hash señuelo para que el
tiempo de respuesta tampoco lo delate.
"""

import hmac
from datetime import UTC, datetime, timedelta
from functools import lru_cache

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.logs import log
from app.models import Cliente, Credencial
from app.schemas.auth import LoginCrear
from app.seguridad.cifrado import hmac_busqueda
from app.seguridad.claves import hashear_clave, verificar_clave
from app.seguridad.teclado import traducir_posiciones

MENSAJE_CREDENCIALES = "Documento, tarjeta o clave incorrectos"


class AutenticacionError(Exception):
    status_code = 401

    def __init__(self, mensaje: str = MENSAJE_CREDENCIALES) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje


class CredencialesInvalidasError(AutenticacionError):
    status_code = 401


class CuentaBloqueadaError(AutenticacionError):
    status_code = 403

    def __init__(self, hasta: datetime) -> None:
        super().__init__(f"Acceso bloqueado por intentos fallidos hasta {hasta:%H:%M} UTC")


class TecladoVencidoError(AutenticacionError):
    status_code = 400

    def __init__(self) -> None:
        super().__init__("El teclado venció o ya se usó: solicite uno nuevo")


@lru_cache
def _hash_senuelo() -> str:
    return hashear_clave("señuelo-para-igualar-tiempos")


def ahora() -> datetime:
    return datetime.now(UTC)


async def buscar_credencial(db: AsyncSession, datos: LoginCrear) -> Credencial | None:
    """Credencial del cliente SOLO si documento y tarjeta coinciden. Bloquea la fila."""
    consulta = (
        select(Credencial)
        .join(Cliente, Cliente.id_cliente == Credencial.id_cliente)
        .where(
            Cliente.documento_hash == hmac_busqueda(datos.documento),
            Cliente.tipo_documento == datos.tipo_documento,
            Cliente.is_active.is_(True),
            Credencial.is_active.is_(True),
        )
        .with_for_update(of=Credencial)
    )
    credencial = await db.scalar(consulta)
    if credencial is None:
        return None
    tarjeta_ok = hmac.compare_digest(credencial.tarjeta_hash, hmac_busqueda(datos.numero_tarjeta))
    return credencial if tarjeta_ok else None


def verificar_no_bloqueada(credencial: Credencial) -> None:
    if credencial.bloqueado_hasta is not None and credencial.bloqueado_hasta > ahora():
        raise CuentaBloqueadaError(credencial.bloqueado_hasta)


async def registrar_fallo(
    db: AsyncSession, credencial: Credencial, mensaje: str = MENSAJE_CREDENCIALES
) -> None:
    """Suma un intento; al llegar al máximo bloquea y responde 403 en vez de 401."""
    ajustes = get_settings()
    credencial.intentos_fallidos += 1
    if credencial.intentos_fallidos >= ajustes.max_intentos:
        credencial.intentos_fallidos = 0
        credencial.bloqueado_hasta = ahora() + timedelta(minutes=ajustes.bloqueo_min)
        await db.commit()
        log.warning("acceso_bloqueado", id_credencial=str(credencial.id_credencial))
        raise CuentaBloqueadaError(credencial.bloqueado_hasta)
    await db.commit()
    log.warning(
        "acceso_fallido",
        id_credencial=str(credencial.id_credencial),
        intentos=credencial.intentos_fallidos,
    )
    raise CredencialesInvalidasError(mensaje)


async def registrar_exito(db: AsyncSession, credencial: Credencial) -> None:
    credencial.intentos_fallidos = 0
    credencial.bloqueado_hasta = None
    await db.commit()


async def autenticar(db: AsyncSession, redis: Redis, datos: LoginCrear) -> Credencial:
    clave = await traducir_posiciones(redis, datos.id_teclado, datos.posiciones)
    if clave is None:
        raise TecladoVencidoError()

    credencial = await buscar_credencial(db, datos)
    if credencial is None:
        verificar_clave(clave, _hash_senuelo())
        raise CredencialesInvalidasError()

    verificar_no_bloqueada(credencial)
    if not verificar_clave(clave, credencial.clave_hash):
        await registrar_fallo(db, credencial)
    await registrar_exito(db, credencial)
    return credencial
