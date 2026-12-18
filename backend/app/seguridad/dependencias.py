"""Dependencias de FastAPI que exigen un token (RNF-03).

Todas responden 401 con `WWW-Authenticate: Bearer` ante cualquier problema con el token.
"""

import hmac
import uuid
from dataclasses import dataclass

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import Cliente, Sesion
from app.redis_cliente import get_redis
from app.seguridad.tokens import TokenInvalidoError, leer_token
from app.services.auth import AutenticacionError, CredencialesInvalidasError
from app.services.sesiones import clave_actividad

esquema_bearer = HTTPBearer(auto_error=False)


class NoAutenticadoError(CredencialesInvalidasError):
    def __init__(self, mensaje: str = "Sesión no válida o vencida") -> None:
        super().__init__(mensaje)


def _clave_mfa_usado(jti: str) -> str:
    return f"mfa_usado:{jti}"


def _leer(credenciales: HTTPAuthorizationCredentials | None, tipo) -> dict:
    if credenciales is None:
        raise NoAutenticadoError("Falta el token")
    try:
        return leer_token(credenciales.credentials, tipo)
    except TokenInvalidoError as error:
        raise NoAutenticadoError() from error


async def token_mfa_pendiente(
    credenciales: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
    redis: Redis = Depends(get_redis),
) -> dict:
    """Payload del token entregado tras la clave. Solo abre las rutas del segundo factor."""
    payload = _leer(credenciales, "mfa_pendiente")
    if await redis.exists(_clave_mfa_usado(payload["jti"])):
        raise NoAutenticadoError("El token de MFA ya se usó: inicie sesión otra vez")
    return payload


async def consumir_token_mfa(redis: Redis, payload: dict, vida_s: int) -> None:
    """Marca el token de MFA como usado: tras completar el MFA no sirve otra vez."""
    await redis.set(_clave_mfa_usado(payload["jti"]), "1", ex=vida_s)


def id_cliente_de(payload: dict) -> uuid.UUID:
    return uuid.UUID(payload["sub"])


@dataclass(frozen=True)
class SesionActual:
    cliente: Cliente
    jti: str


async def sesion_actual(
    credenciales: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> SesionActual:
    """Sesión verificada: token de sesión válido + actividad en los últimos 5 min + no revocada.

    Cada petición válida renueva la ventana de inactividad (EXPIRE devuelve 0 si la clave ya
    no existe: la sesión murió por inactividad aunque el JWT siga vigente).
    """
    payload = _leer(credenciales, "sesion")
    renovada = await redis.expire(clave_actividad(payload["jti"]), get_settings().inactividad_s)
    if not renovada:
        raise NoAutenticadoError("Sesión cerrada por inactividad")

    cliente = await db.scalar(
        select(Cliente)
        .join(Sesion, Sesion.id_cliente == Cliente.id_cliente)
        .where(
            Sesion.jti == payload["jti"],
            Sesion.id_cliente == id_cliente_de(payload),
            Sesion.revocada.is_(False),
            Cliente.is_active.is_(True),
        )
    )
    if cliente is None:
        raise NoAutenticadoError()
    return SesionActual(cliente=cliente, jti=payload["jti"])


async def usuario_actual(sesion: SesionActual = Depends(sesion_actual)) -> Cliente:
    """Dependencia obligatoria de toda ruta de datos (RNF-03)."""
    return sesion.cliente


class NoAutorizadoError(AutenticacionError):
    status_code = 403

    def __init__(self, rol: str) -> None:
        super().__init__(f"Se requiere la clave de {rol}")


def _verificar_clave(configurada: str | None, recibida: str | None, rol: str) -> None:
    """Limitación del banco emulado: clave compartida por rol, no un usuario por persona.
    Sin la clave configurada en el .env, nadie entra."""
    if configurada is None or recibida is None or not hmac.compare_digest(recibida, configurada):
        raise NoAutorizadoError(rol)


async def admin_actual(
    cliente: Cliente = Depends(usuario_actual),
    x_admin_key: str | None = Header(default=None),
) -> Cliente:
    """Sesión válida + X-Admin-Key (cambio Blue-Green del modelo)."""
    _verificar_clave(get_settings().admin_clave_b64, x_admin_key, "administrador")
    return cliente


async def asesor_actual(
    cliente: Cliente = Depends(usuario_actual),
    x_asesor_key: str | None = Header(default=None),
) -> Cliente:
    """Sesión válida + X-Asesor-Key (bandeja del asesor humano)."""
    _verificar_clave(get_settings().asesor_clave_b64, x_asesor_key, "asesor")
    return cliente
