"""Tipos compartidos por varios esquemas."""

import uuid
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Moneda = Literal["PEN", "USD"]
CodigoTOTP = Annotated[str, StringConstraints(pattern=r"^\d{6}$")]


class EsquemaEntrada(BaseModel):
    """Rechaza campos desconocidos: lo que manda el cliente se valida completo."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EsquemaSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PruebaMFA(EsquemaEntrada):
    """Step-up: huella (desafío firmado con HMAC) o código TOTP."""

    metodo: Literal["totp", "biometria"]
    codigo_totp: CodigoTOTP | None = None
    id_desafio: uuid.UUID | None = None
    firma: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None = Field(
        default=None, description="HMAC-SHA256 del desafío en hexadecimal"
    )

    @model_validator(mode="after")
    def validar_campos_del_metodo(self) -> Self:
        if self.metodo == "totp" and self.codigo_totp is None:
            raise ValueError("el método totp requiere codigo_totp")
        if self.metodo == "biometria" and (self.id_desafio is None or self.firma is None):
            raise ValueError("el método biometria requiere id_desafio y firma")
        return self
