"""Autenticación (RNF-03): teclado aleatorio, login con Argon2 y bloqueo, MFA.

Pendiente de la capa 2: `dispositivos` y `biometria/*` siguen siendo mock hasta B1-08.
"""

import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Request, status
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import mocks
from app.config import get_settings
from app.database import get_db
from app.limitador import limitador
from app.models import Dispositivo
from app.redis_cliente import get_redis
from app.schemas.auth import (
    BiometriaVerificarCrear,
    DesafioCrear,
    DesafioSalida,
    DispositivoCrear,
    DispositivoSalida,
    EnrolamientoTotpSalida,
    LoginCrear,
    LoginSalida,
    TecladoSalida,
    TokenSalida,
    TotpCrear,
)
from app.seguridad.dependencias import (
    SesionActual,
    consumir_token_mfa,
    id_cliente_de,
    sesion_actual,
    token_mfa_pendiente,
    usuario_actual,
)
from app.seguridad.teclado import crear_teclado
from app.seguridad.tokens import emitir_token
from app.services import mfa
from app.services.auth import autenticar
from app.services.sesiones import cerrar_sesion, crear_sesion

router = APIRouter(prefix="/auth", tags=["auth"])

LIMITE_LOGIN = get_settings().limite_login


def _token() -> TokenSalida:
    return TokenSalida(access_token=mocks.TOKEN_MOCK, expira_en_s=get_settings().vida_token_s)


@router.get("/teclado", response_model=TecladoSalida)
async def obtener_teclado(redis: Redis = Depends(get_redis)) -> TecladoSalida:
    id_teclado, digitos = await crear_teclado(redis)
    return TecladoSalida(id_teclado=id_teclado, digitos=digitos)


@router.post("/login", response_model=LoginSalida)
@limitador.limit(LIMITE_LOGIN)
async def login(
    request: Request,
    datos: LoginCrear,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> LoginSalida:
    credencial = await autenticar(db, redis, datos)
    dispositivos = await db.scalar(
        select(func.count())
        .select_from(Dispositivo)
        .where(Dispositivo.id_cliente == credencial.id_cliente, Dispositivo.is_active.is_(True))
    )
    vida = get_settings().vida_token_mfa_s
    token = emitir_token(credencial.id_cliente, "mfa_pendiente", vida)
    return LoginSalida(
        token_mfa=token.token,
        metodos_mfa=["totp", "biometria"] if dispositivos else ["totp"],
        requiere_enrolar_totp=credencial.totp_secreto_cifrado is None,
        expira_en_s=vida,
    )


@router.post("/mfa/totp", response_model=TokenSalida)
@limitador.limit(LIMITE_LOGIN)
async def verificar_totp(
    request: Request,
    datos: TotpCrear,
    payload: dict = Depends(token_mfa_pendiente),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> TokenSalida:
    """Header `Authorization: Bearer <token_mfa>`. Entrega el token de sesión."""
    id_cliente = id_cliente_de(payload)
    await mfa.verificar(db, redis, id_cliente, datos.codigo)
    ajustes = get_settings()
    await consumir_token_mfa(redis, payload, ajustes.vida_token_mfa_s)
    sesion = await crear_sesion(db, redis, id_cliente, "totp")
    return TokenSalida(
        access_token=sesion.token,
        expira_en_s=ajustes.vida_token_s,
        inactividad_max_s=ajustes.inactividad_s,
    )


@router.post("/mfa/totp/enrolar", response_model=EnrolamientoTotpSalida)
async def enrolar_totp(
    payload: dict = Depends(token_mfa_pendiente),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> EnrolamientoTotpSalida:
    """Header `Authorization: Bearer <token_mfa>`. Solo si el cliente aún no tiene TOTP."""
    return await mfa.enrolar(db, redis, id_cliente_de(payload))


@router.post(
    "/dispositivos",
    response_model=DispositivoSalida,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(usuario_actual)],
)
async def registrar_dispositivo(datos: DispositivoCrear) -> DispositivoSalida:
    """MOCK hasta B1-08, pero ya exige sesión."""
    return DispositivoSalida(
        id_dispositivo=uuid.uuid4(), clave_dispositivo_b64="bW9jay1jbGF2ZS1kaXNwb3NpdGl2bw=="
    )


@router.post("/biometria/desafio", response_model=DesafioSalida)
async def crear_desafio(datos: DesafioCrear) -> DesafioSalida:
    return DesafioSalida(
        id_desafio=uuid.uuid4(),
        valor=uuid.uuid4().hex,
        expira_en=mocks.AHORA + timedelta(minutes=2),
    )


@router.post("/biometria/verificar", response_model=TokenSalida)
async def verificar_biometria(datos: BiometriaVerificarCrear) -> TokenSalida:
    return _token()


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    sesion: SesionActual = Depends(sesion_actual),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> None:
    await cerrar_sesion(db, redis, sesion.jti)
