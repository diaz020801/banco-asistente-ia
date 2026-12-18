"""Configuración leída de variables de entorno (.env). Nada secreto vive en el código."""

import base64
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LONGITUD_CLAVE_AES = 32  # AES-256


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    entorno: str = "desarrollo"
    log_nivel: str = "INFO"
    database_url: str
    database_url_pruebas: str | None = None
    # Caché de consultas preparadas de asyncpg. Poner 0 SOLO con el pooler de Supabase en modo
    # transacción (puerto 6543): sin caché cada consulta tarda ~45 ms más (medido el 22/10/2026).
    db_statement_cache_size: int = 100
    clave_cifrado_b64: str = Field(repr=False)
    clave_hmac_b64: str = Field(repr=False)
    jwt_secreto_b64: str = Field(repr=False)
    # Header X-Admin-Key de las rutas /admin (RNF-04). Sin configurar: /admin queda cerrado.
    admin_clave_b64: str | None = Field(default=None, repr=False)
    # Header X-Asesor-Key de la bandeja del asesor humano. Sin configurar: /asesor queda cerrado.
    asesor_clave_b64: str | None = Field(default=None, repr=False)
    redis_url: str = "redis://localhost:6379/0"
    cors_origenes: str = "http://localhost:5173"
    # Segundo motor de enmascarado (Presidio + spaCy). Desactivarlo solo para depurar.
    enmascarado_presidio: bool = True
    # "falso" (pruebas y desarrollo sin GPU) u "ollama" (capa 6)
    llm_proveedor: Literal["falso", "ollama"] = "falso"
    ollama_url: str = "http://localhost:11434"
    embeddings_modelo: str = "bge-m3"  # en CPU: ver services/ia/embeddings.py
    # Caché semántica de respuestas informativas (RNF-01)
    cache_umbral: float = 0.92
    cache_ttl_s: int = 24 * 3600
    cache_max_entradas: int = 500
    precalentar: bool = True  # al iniciar: carga el modelo y cachea las preguntas frecuentes
    # RAG (pgvector): fragmentos por pregunta y distancia coseno máxima para considerarlo relevante
    rag_k: int = 3
    # Calibrado con bge-m3 el 23/10/2026: con respuesta ≤ 0,400; sin respuesta ≥ 0,425.
    rag_distancia_maxima: float = 0.41
    # El modelo de cada conversación sale de la tabla modelo_ia (Blue-Green), no de aquí.
    ollama_keep_alive: str = "30m"  # modelo residente en la GPU: sin arranque en frío (RNF-01)
    ollama_max_tokens: int = 150  # respuestas informativas cortas (RNF-01)

    # RNF-03: tiempos de vida y límites de la autenticación
    vida_token_s: int = 900
    vida_token_mfa_s: int = 120
    inactividad_s: int = 300
    vida_teclado_s: int = 120
    vida_totp_pendiente_s: int = 600
    max_intentos: int = 3
    bloqueo_min: int = 30
    limite_login: str = "5/minute"

    @field_validator(
        "clave_cifrado_b64", "clave_hmac_b64", "jwt_secreto_b64", "admin_clave_b64",
        "asesor_clave_b64",
    )  # fmt: skip
    @classmethod
    def validar_clave(cls, valor: str | None) -> str | None:
        if valor is None:
            return valor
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
    def jwt_secreto(self) -> bytes:
        return base64.b64decode(self.jwt_secreto_b64)

    @property
    def lista_cors(self) -> list[str]:
        return [origen.strip() for origen in self.cors_origenes.split(",") if origen.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
