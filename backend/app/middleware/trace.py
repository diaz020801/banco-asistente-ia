"""Asigna un trace_id a cada petición y lo devuelve en la cabecera X-Trace-Id.

ASGI puro (no BaseHTTPMiddleware) para no interferir con el streaming SSE del chat.
"""

import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

CABECERA = b"x-trace-id"


class TraceIdMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        trace_id = uuid.uuid4().hex
        scope.setdefault("state", {})["trace_id"] = trace_id

        async def enviar(mensaje: Message) -> None:
            if mensaje["type"] == "http.response.start":
                mensaje.setdefault("headers", []).append((CABECERA, trace_id.encode()))
            await send(mensaje)

        await self.app(scope, receive, enviar)
