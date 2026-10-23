"""MOCK capa 1: chat con streaming SSE. Se reemplaza en la capa 4 (orquestador + LLMFalso).

El mock decide por palabras clave: "bloque" → acción pendiente de bloqueo, "asesor" o "humano"
→ derivación, cualquier otra cosa → consulta de saldo.
"""

import json
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException, status
from sse_starlette.sse import EventSourceResponse

from app import mocks
from app.schemas.chat import (
    AccionSalida,
    ConversacionDetalleSalida,
    ConversacionSalida,
    MensajeCrear,
)
from app.schemas.comunes import PruebaMFA

router = APIRouter(prefix="/chat", tags=["chat"])

Evento = dict[str, str]


def _evento(nombre: str, datos: dict) -> Evento:
    return {"event": nombre, "data": json.dumps(datos, ensure_ascii=False)}


def _respuesta_saldo() -> list[Evento]:
    return [
        _evento("meta", {"intencion": "consultar_saldo", "confianza": 0.99}),
        _evento("token", {"texto": "Tu Cuenta Simple Soles"}),
        _evento("token", {"texto": " tiene un saldo disponible de S/ 4,850.75."}),
    ]


def _respuesta_bloqueo() -> list[Evento]:
    resumen = {"ultimos4": "7890", "tipo": "bloqueo_temporal"}
    return [
        _evento("meta", {"intencion": "bloquear_tarjeta", "confianza": 0.99}),
        _evento("token", {"texto": "Preparé el bloqueo de tu tarjeta terminada en 7890."}),
        _evento("token", {"texto": " Confírmalo con tu huella o tu código TOTP."}),
        _evento(
            "accion",
            {"id_accion": str(mocks.ID_ACCION), "tipo": "bloquear_tarjeta", "resumen": resumen},
        ),
    ]


def _respuesta_derivacion() -> list[Evento]:
    return [
        _evento("meta", {"intencion": "fuera_de_dominio", "confianza": 0.62}),
        _evento("token", {"texto": "Te comunico con un asesor para ayudarte mejor."}),
        _evento("derivar", {"asesor": "Martín Alvarado"}),
    ]


def _elegir_respuesta(texto: str) -> list[Evento]:
    texto = texto.lower()
    if "bloque" in texto:
        return _respuesta_bloqueo()
    if "asesor" in texto or "humano" in texto:
        return _respuesta_derivacion()
    return _respuesta_saldo()


def _validar_conversacion(id_conversacion: uuid.UUID) -> None:
    if id_conversacion != mocks.ID_CONVERSACION:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversación no encontrada")


@router.post(
    "/conversaciones", response_model=ConversacionSalida, status_code=status.HTTP_201_CREATED
)
async def crear_conversacion() -> ConversacionSalida:
    return ConversacionSalida.model_validate(mocks.CONVERSACION.model_dump())


@router.post("/conversaciones/{id_conversacion}/mensajes")
async def enviar_mensaje(id_conversacion: uuid.UUID, datos: MensajeCrear) -> EventSourceResponse:
    _validar_conversacion(id_conversacion)
    trace_id = uuid.uuid4().hex
    eventos = _elegir_respuesta(datos.contenido)

    async def generar() -> AsyncIterator[Evento]:
        meta = json.loads(eventos[0]["data"]) | {"trace_id": trace_id}
        yield _evento("meta", meta)
        for evento in eventos[1:]:
            yield evento
        yield _evento("done", {"latencia_ms": 42})

    return EventSourceResponse(generar())


@router.post("/acciones/{id_accion}/confirmar", response_model=AccionSalida)
async def confirmar_accion(id_accion: uuid.UUID, datos: PruebaMFA) -> AccionSalida:
    if id_accion != mocks.ID_ACCION:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Acción no encontrada")
    return AccionSalida(
        id_accion=id_accion,
        tipo="bloquear_tarjeta",
        estado="confirmada",
        resultado={"ultimos4": "7890", "estado_tarjeta": "bloqueo_temporal"},
    )


@router.get("/conversaciones/{id_conversacion}", response_model=ConversacionDetalleSalida)
async def obtener_conversacion(id_conversacion: uuid.UUID) -> ConversacionDetalleSalida:
    _validar_conversacion(id_conversacion)
    return mocks.CONVERSACION
