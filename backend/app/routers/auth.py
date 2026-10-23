"""MOCK capa 1: autenticación (RNF-03). Se reemplaza por la lógica real en la capa 2.

Para probar errores desde el frontend: la clave "000000" y el TOTP "000000" responden 401.
"""

import random
import uuid
from datetime import timedelta

from fastapi import APIRouter, HTTPException, status

from app import mocks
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

router = APIRouter(prefix="/auth", tags=["auth"])

VALOR_RECHAZADO = "000000"
VIDA_TOKEN_S = 900
VIDA_TOKEN_MFA_S = 120


def _token() -> TokenSalida:
    return TokenSalida(access_token=mocks.TOKEN_MOCK, expira_en_s=VIDA_TOKEN_S)


@router.get("/teclado", response_model=TecladoSalida)
async def obtener_teclado() -> TecladoSalida:
    return TecladoSalida(id_teclado=uuid.uuid4(), digitos=random.sample(range(10), 10))  # noqa: S311


@router.post("/login", response_model=LoginSalida)
async def login(datos: LoginCrear) -> LoginSalida:
    if datos.clave == VALOR_RECHAZADO:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciales incorrectas")
    return LoginSalida(
        token_mfa="mock.token.mfa",  # noqa: S106
        metodos_mfa=["totp", "biometria"],
        expira_en_s=VIDA_TOKEN_MFA_S,
    )


@router.post("/mfa/totp", response_model=TokenSalida)
async def verificar_totp(datos: TotpCrear) -> TokenSalida:
    if datos.codigo == VALOR_RECHAZADO:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Código incorrecto")
    return _token()


@router.post("/mfa/totp/enrolar", response_model=EnrolamientoTotpSalida)
async def enrolar_totp() -> EnrolamientoTotpSalida:
    return EnrolamientoTotpSalida(
        otpauth_uri="otpauth://totp/BancoAmazonico:carlos?secret=MOCKMOCKMOCKMOCK&issuer=BancoAmazonico",
        qr_png_base64="",
    )


@router.post("/dispositivos", response_model=DispositivoSalida, status_code=status.HTTP_201_CREATED)
async def registrar_dispositivo(datos: DispositivoCrear) -> DispositivoSalida:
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
async def logout() -> None:
    return None
