"""trace_id por petición (cabecera X-Trace-Id) y una línea de log al terminar cada respuesta.

ASGI puro (no BaseHTTPMiddleware) para no interferir con el streaming SSE del chat: la duración
registrada es hasta que termina de enviarse la respuesta, incluido el streaming.
La línea de log lleva la ruta SIN la query string (puede traer un CCI) y la IP como HMAC.
"""

import time
import uuid

import structlog
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.logs import log
from app.seguridad.cifrado import hmac_busqueda

CABECERA = b"x-trace-id"


class TraceIdMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        inicio = time.perf_counter()
        trace_id = uuid.uuid4().hex
        # `inicio` también lo usa el chat: el ttft de RNF-01 cuenta desde que la petición entra a
        # la aplicación, con la autenticación y la espera de las dependencias incluidas.
        scope.setdefault("state", {}).update(trace_id=trace_id, inicio=inicio)
        structlog.contextvars.bind_contextvars(trace_id=trace_id)
        estado = {"codigo": 500}

        async def enviar(mensaje: Message) -> None:
            if mensaje["type"] == "http.response.start":
                estado["codigo"] = mensaje["status"]
                mensaje.setdefault("headers", []).append((CABECERA, trace_id.encode()))
            await send(mensaje)

        try:
            await self.app(scope, receive, enviar)
        finally:
            cliente = scope.get("client")
            log.info(
                "peticion",
                metodo=scope["method"],
                ruta=scope["path"],
                estado=estado["codigo"],
                duracion_ms=round((time.perf_counter() - inicio) * 1000, 1),
                ip_hash=hmac_busqueda(cliente[0])[:16] if cliente else None,
            )
            structlog.contextvars.unbind_contextvars("trace_id")
