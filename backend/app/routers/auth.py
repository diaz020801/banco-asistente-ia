"""Autenticación (RNF-03): teclado aleatorio, login con Argon2 y bloqueo, MFA con TOTP o huella."""

from fastapi import APIRouter, Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.limitador import limitador
from app.models import Cliente, Dispositivo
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
    Operacion,
    OperacionAccion,
    OperacionBloqueo,
    OperacionLogin,
    OperacionTransferencia,
    TecladoSalida,
    TokenSalida,
    TotpCrear,
)
from app.seguridad.biometria import (
    PROPOSITO_LOGIN,
    proposito_accion,
    proposito_bloqueo,
    proposito_transferencia,
)
from app.seguridad.dependencias import (
    SesionActual,
    consumir_token_mfa,
    esquema_bearer,
    id_cliente_de,
    sesion_actual,
    token_mfa_pendiente,
    usuario_actual,
)
from app.seguridad.teclado import crear_teclado
from app.seguridad.tokens import emitir_token
from app.services import biometria, dispositivos, mfa
from app.services.auth import autenticar
from app.services.sesiones import cerrar_sesion, crear_sesion

router = APIRouter(prefix="/auth", tags=["auth"])

LIMITE_LOGIN = get_settings().limite_login


async def _iniciar_sesion(
    db: AsyncSession, redis: Redis, payload_mfa: dict, metodo: str
) -> TokenSalida:
    """Tras el segundo factor: invalida el token_mfa y crea la sesión."""
    ajustes = get_settings()
    await consumir_token_mfa(redis, payload_mfa, ajustes.vida_token_mfa_s)
    sesion = await crear_sesion(db, redis, id_cliente_de(payload_mfa), metodo)
    return TokenSalida(
        access_token=sesion.token,
        expira_en_s=ajustes.vida_token_s,
        inactividad_max_s=ajustes.inactividad_s,
    )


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
    await mfa.verificar(db, redis, id_cliente_de(payload), datos.codigo)
    return await _iniciar_sesion(db, redis, payload, "totp")


@router.post("/mfa/totp/enrolar", response_model=EnrolamientoTotpSalida)
async def enrolar_totp(
    payload: dict = Depends(token_mfa_pendiente),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> EnrolamientoTotpSalida:
    """Header `Authorization: Bearer <token_mfa>`. Solo si el cliente aún no tiene TOTP."""
    return await mfa.enrolar(db, redis, id_cliente_de(payload))


@router.post("/dispositivos", response_model=DispositivoSalida, status_code=status.HTTP_201_CREATED)
async def registrar_dispositivo(
    datos: DispositivoCrear,
    cliente: Cliente = Depends(usuario_actual),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> DispositivoSalida:
    """Requiere sesión y un código TOTP. La clave del dispositivo se entrega una sola vez."""
    return await dispositivos.registrar_dispositivo(db, redis, cliente.id_cliente, datos)


def proposito_de(operacion: Operacion) -> str:
    """Traduce la operación pedida al `proposito` que quedará ligado al desafío."""
    match operacion:
        case OperacionAccion():
            return proposito_accion(operacion.id_accion)
        case OperacionBloqueo():
            return proposito_bloqueo(operacion.id_tarjeta, operacion.estado)
        case OperacionTransferencia():
            return proposito_transferencia(
                operacion.id_cuenta_origen,
                operacion.cci_destino,
                operacion.cuenta_destino,
                operacion.monto,
                operacion.moneda,
            )
        case _:
            return PROPOSITO_LOGIN


@router.post("/biometria/desafio", response_model=DesafioSalida)
@limitador.limit(LIMITE_LOGIN)
async def crear_desafio(
    request: Request,
    datos: DesafioCrear,
    credenciales: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> DesafioSalida:
    """Login (sin `operacion`): `Bearer <token_mfa>`. Step-up: `Bearer <access_token>` y la
    `operacion` exacta que se va a confirmar."""
    if isinstance(datos.operacion, OperacionLogin):
        id_cliente = id_cliente_de(await token_mfa_pendiente(credenciales, redis))
    else:
        id_cliente = (await sesion_actual(credenciales, db, redis)).cliente.id_cliente
    proposito = proposito_de(datos.operacion)
    return await biometria.crear_desafio(db, id_cliente, datos.id_dispositivo, proposito)


@router.post("/biometria/verificar", response_model=TokenSalida)
@limitador.limit(LIMITE_LOGIN)
async def verificar_biometria(
    request: Request,
    datos: BiometriaVerificarCrear,
    payload: dict = Depends(token_mfa_pendiente),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> TokenSalida:
    """Header `Authorization: Bearer <token_mfa>`. Huella como segundo factor del login."""
    id_cliente = id_cliente_de(payload)
    await mfa.verificar_biometria(db, id_cliente, datos.id_desafio, datos.firma, PROPOSITO_LOGIN)
    return await _iniciar_sesion(db, redis, payload, "biometria")


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    sesion: SesionActual = Depends(sesion_actual),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> None:
    await cerrar_sesion(db, redis, sesion.jti)
