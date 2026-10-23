"""Límite de intentos por IP con slowapi, guardado en Redis (RNF-03).

Detrás de Caddy (capa 7) la IP real llega en X-Forwarded-For: se ajusta la key_func ahí.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import get_settings

limitador = Limiter(key_func=get_remote_address, storage_uri=get_settings().redis_url)
