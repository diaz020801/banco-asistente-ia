"""Punto de entrada de la API: CORS, routers y /health."""

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import admin, asesor, auth, chat, cuentas, tarjetas, transferencias

PREFIJO_API = "/api/v1"


def crear_app() -> FastAPI:
    app = FastAPI(
        title="Banco Amazónico: asistente virtual con IA",
        version="0.1.0",
        description="Banco emulado (datos de prueba). Capa 1: endpoints mock.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().lista_cors,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type", "X-Idempotency-Key"],
    )

    api = APIRouter(prefix=PREFIJO_API)
    for modulo in (auth, cuentas, tarjetas, transferencias, chat, asesor, admin):
        api.include_router(modulo.router)
    app.include_router(api)

    @app.get("/health", tags=["salud"])
    async def health() -> dict[str, bool]:
        return {"ok": True}

    return app


app = crear_app()
