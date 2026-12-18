"""Emisión y lectura de JWT firmados con HS256 (RNF-03).

Hay dos tipos de token y no son intercambiables:
- `mfa_pendiente`: tras la clave; solo sirve para completar el segundo factor.
- `sesion`: tras el MFA; abre las rutas de datos.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt

from app.config import get_settings

ALGORITMO = "HS256"
CLAIMS_OBLIGATORIOS = ["exp", "iat", "sub", "jti", "tipo"]

TipoToken = Literal["mfa_pendiente", "sesion"]


class TokenInvalidoError(Exception):
    """Firma mala, vencido, mal formado o de otro tipo."""


@dataclass(frozen=True)
class TokenEmitido:
    token: str
    jti: str
    expira_en: datetime


def emitir_token(id_cliente: uuid.UUID, tipo: TipoToken, vida_s: int, **extra: str) -> TokenEmitido:
    ahora = datetime.now(UTC)
    jti = uuid.uuid4().hex
    expira_en = ahora + timedelta(seconds=vida_s)
    payload = {
        "sub": str(id_cliente),
        "jti": jti,
        "tipo": tipo,
        "iat": ahora,
        "exp": expira_en,
        **extra,
    }
    token = jwt.encode(payload, get_settings().jwt_secreto, algorithm=ALGORITMO)
    return TokenEmitido(token=token, jti=jti, expira_en=expira_en)


def leer_token(token: str, tipo: TipoToken) -> dict:
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secreto,
            algorithms=[ALGORITMO],
            options={"require": CLAIMS_OBLIGATORIOS},
        )
    except jwt.PyJWTError as error:
        raise TokenInvalidoError(str(error)) from error
    if payload["tipo"] != tipo:
        raise TokenInvalidoError(f"se esperaba un token de tipo {tipo}")
    return payload
