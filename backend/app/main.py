"""Punto de entrada de la API: CORS, routers y /health."""

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import get_settings
from app.limitador import limitador
from app.middleware.trace import TraceIdMiddleware
from app.routers import admin, asesor, auth, chat, cuentas, tarjetas, transferencias
from app.seguridad.dependencias import usuario_actual
from app.services.auth import AutenticacionError
from app.services.errores import NegocioError

PREFIJO_API = "/api/v1"


async def manejar_error_negocio(request: Request, error: NegocioError) -> JSONResponse:
    return JSONResponse({"detail": error.mensaje, **error.extra}, error.status_code)


async def manejar_error_auth(request: Request, error: AutenticacionError) -> JSONResponse:
    cabeceras = {"WWW-Authenticate": "Bearer"} if error.status_code == 401 else None
    return JSONResponse({"detail": error.mensaje}, error.status_code, headers=cabeceras)


def crear_app() -> FastAPI:
    app = FastAPI(
        title="Banco Amazónico: asistente virtual con IA",
        version="0.1.0",
        description=(
            "Banco emulado (datos de prueba). Autenticación real (capa 2); cuentas, tarjetas, "
            "transferencias, chat, asesor y admin aún devuelven datos mock, pero exigen sesión."
        ),
    )
    app.state.limiter = limitador
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_exception_handler(AutenticacionError, manejar_error_auth)
    app.add_exception_handler(NegocioError, manejar_error_negocio)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().lista_cors,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "X-Idempotency-Key"],
        expose_headers=["X-Trace-Id"],
    )
    app.add_middleware(TraceIdMiddleware)

    api = APIRouter(prefix=PREFIJO_API)
    api.include_router(auth.router)
    # RNF-03: todas las rutas de datos exigen sesión verificada (JWT + MFA + actividad).
    for modulo in (cuentas, tarjetas, transferencias, chat, asesor, admin):
        api.include_router(modulo.router, dependencies=[Depends(usuario_actual)])
    app.include_router(api)

    @app.get("/health", tags=["salud"])
    async def health() -> dict[str, bool]:
        return {"ok": True}

    return app


app = crear_app()
