"""Configuración leída de variables de entorno (.env). Nada secreto vive en el código."""

import base64
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LONGITUD_CLAVE_AES = 32  # AES-256


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    entorno: str = "desarrollo"
    database_url: str
    database_url_pruebas: str | None = None
    clave_cifrado_b64: str = Field(repr=False)
    clave_hmac_b64: str = Field(repr=False)
    cors_origenes: str = "http://localhost:5173"

    @field_validator("clave_cifrado_b64", "clave_hmac_b64")
    @classmethod
    def validar_clave(cls, valor: str) -> str:
        if len(base64.b64decode(valor, validate=True)) != LONGITUD_CLAVE_AES:
            raise ValueError("la clave debe ser de 32 bytes codificados en base64")
        return valor

    @property
    def clave_cifrado(self) -> bytes:
        return base64.b64decode(self.clave_cifrado_b64)

    @property
    def clave_hmac(self) -> bytes:
        return base64.b64decode(self.clave_hmac_b64)

    @property
    def lista_cors(self) -> list[str]:
        return [origen.strip() for origen in self.cors_origenes.split(",") if origen.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
