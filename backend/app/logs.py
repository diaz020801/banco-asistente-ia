"""Logs estructurados (JSON) sin datos personales (RNF-02).

- Una línea por petición (middleware) y eventos puntuales (chat, autenticación), con trace_id.
- Nunca se registra el cuerpo de la petición ni la query string (p. ej. ?cci=…).
- Red de seguridad final: todo texto pasa por el enmascarado (regex) y los campos sensibles por
  nombre se omiten. Uvicorn corre con --no-access-log porque su log sí escribe la query.
"""

import logging
import sys
from typing import Any

import structlog

from app.config import get_settings
from app.services.ia.enmascarado import enmascarar

CAMPOS_OMITIDOS = {
    "contenido", "texto", "mensaje_cliente", "entidades", "clave", "codigo", "codigo_totp",
    "firma", "documento", "numero_tarjeta", "cci", "token", "authorization", "password",
}  # fmt: skip
# Los genera el servidor (hex aleatorio, hash, fecha): no traen datos del cliente y el enmascarado
# los rompería (un trace_id con 8 dígitos seguidos parece un DNI).
CAMPOS_DEL_SERVIDOR = {"trace_id", "ip_hash", "timestamp", "level"}


def _sin_datos_personales(_logger: Any, _metodo: str, evento: dict[str, Any]) -> dict[str, Any]:
    limpio = {}
    for clave, valor in evento.items():
        if clave.lower() in CAMPOS_OMITIDOS:
            limpio[clave] = "[omitido]"
        elif isinstance(valor, str) and clave not in CAMPOS_DEL_SERVIDOR:
            limpio[clave] = enmascarar(valor, con_presidio=False).texto
        else:
            limpio[clave] = valor
    return limpio


def configurar_logs() -> None:
    nivel = logging.getLevelNamesMapping()[get_settings().log_nivel.upper()]
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            _sin_datos_personales,
            structlog.processors.JSONRenderer(ensure_ascii=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(nivel),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=False,
    )


log = structlog.get_logger("banco")
