import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas.comunes import CodigoTOTP, EsquemaEntrada, EsquemaSalida
from app.schemas.transferencias import DatosTransferencia


class TecladoSalida(EsquemaSalida):
    id_teclado: uuid.UUID
    digitos: list[int] = Field(description="Los dígitos 0-9 en el orden en que se muestran")


class LoginCrear(EsquemaEntrada):
    tipo_documento: Literal["DNI", "CE", "RUC"]
    documento: Annotated[str, StringConstraints(pattern=r"^\d{8,12}$")]
    numero_tarjeta: Annotated[str, StringConstraints(pattern=r"^\d{13,19}$")]
    id_teclado: uuid.UUID
    posiciones: list[Annotated[int, Field(ge=0, le=9)]] = Field(
        min_length=6,
        max_length=6,
        description="Posiciones tocadas en el teclado aleatorio (0-9), no los dígitos",
    )


class LoginSalida(EsquemaSalida):
    token_mfa: str = Field(description="Token temporal: solo sirve para completar el MFA")
    metodos_mfa: list[Literal["totp", "biometria"]]
    requiere_enrolar_totp: bool = Field(
        description="True si el cliente aún no tiene TOTP: debe llamar a /mfa/totp/enrolar"
    )
    expira_en_s: int


class TotpCrear(EsquemaEntrada):
    codigo: CodigoTOTP


class TokenSalida(EsquemaSalida):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - tipo de token OAuth 2.0, no una clave
    expira_en_s: int
    inactividad_max_s: int = 300


class EnrolamientoTotpSalida(EsquemaSalida):
    otpauth_uri: str
    qr_png_base64: str


class DispositivoCrear(EsquemaEntrada):
    nombre: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    codigo_totp: CodigoTOTP


class DispositivoSalida(EsquemaSalida):
    id_dispositivo: uuid.UUID
    clave_dispositivo_b64: str = Field(description="Se entrega una sola vez; la app la protege")


class OperacionLogin(EsquemaEntrada):
    tipo: Literal["login"] = "login"


class OperacionAccion(EsquemaEntrada):
    tipo: Literal["accion"]
    id_accion: uuid.UUID


class OperacionBloqueo(EsquemaEntrada):
    tipo: Literal["bloqueo"]
    id_tarjeta: uuid.UUID
    estado: Literal["bloqueo_temporal", "bloqueada"]


class OperacionTransferencia(DatosTransferencia):
    """Los mismos datos que luego irán en POST /transferencias."""

    tipo: Literal["transferencia"]


Operacion = Annotated[
    OperacionLogin | OperacionAccion | OperacionBloqueo | OperacionTransferencia,
    Field(discriminator="tipo"),
]


class DesafioCrear(EsquemaEntrada):
    id_dispositivo: uuid.UUID
    operacion: Operacion = Field(
        default_factory=OperacionLogin,
        description="Qué se confirmará con la firma. Sin este campo: login (con token_mfa).",
    )


class DesafioSalida(EsquemaSalida):
    id_desafio: uuid.UUID
    valor: str
    expira_en: datetime


class BiometriaVerificarCrear(EsquemaEntrada):
    id_desafio: uuid.UUID
    firma: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
