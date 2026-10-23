"""Chat con streaming SSE.

Capa 3: conversaciones, historial, acciones pendientes y su confirmación son REALES.
El texto de las respuestas sigue siendo MOCK hasta la capa 4 (orquestador + LLMFalso): se decide
por palabras clave. "bloque" → acción pendiente real de bloqueo temporal sobre la tarjeta activa
del cliente; "asesor" o "humano" → derivación; cualquier otra cosa → consulta de saldo.
"""

import json
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Request, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.database import get_db
from app.models import Cliente
from app.redis_cliente import get_redis
from app.schemas.chat import (
    AccionSalida,
    ConversacionDetalleSalida,
    ConversacionSalida,
    MensajeCrear,
)
from app.schemas.comunes import PruebaMFA
from app.seguridad.dependencias import usuario_actual
from app.services import acciones, conversaciones, tarjetas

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


def _respuesta_derivacion() -> list[Evento]:
    return [
        _evento("meta", {"intencion": "fuera_de_dominio", "confianza": 0.62}),
        _evento("token", {"texto": "Te comunico con un asesor para ayudarte mejor."}),
        _evento("derivar", {"asesor": "Martín Alvarado"}),
    ]


async def _respuesta_bloqueo(
    db: AsyncSession, id_cliente: uuid.UUID, id_conversacion: uuid.UUID
) -> list[Evento]:
    meta = _evento("meta", {"intencion": "bloquear_tarjeta", "confianza": 0.99})
    activa = next(
        (t for t in await tarjetas.listar_tarjetas(db, id_cliente) if t.estado == "activa"), None
    )
    if activa is None:
        return [meta, _evento("token", {"texto": "No encontré una tarjeta activa para bloquear."})]

    tipo = "bloqueo_temporal"
    accion = await acciones.crear_accion_pendiente(
        db,
        id_conversacion,
        "bloquear_tarjeta",
        {"id_tarjeta": str(activa.id_tarjeta), "tipo": tipo},
    )
    await db.commit()
    resumen = {"ultimos4": activa.ultimos4, "tipo": tipo}
    return [
        meta,
        _evento(
            "token", {"texto": f"Preparé el bloqueo de tu tarjeta terminada en {activa.ultimos4}."}
        ),
        _evento("token", {"texto": " Confírmalo con tu huella o tu código TOTP."}),
        _evento(
            "accion",
            {"id_accion": str(accion.id_accion), "tipo": "bloquear_tarjeta", "resumen": resumen},
        ),
    ]


async def _elegir_respuesta(
    db: AsyncSession, id_cliente: uuid.UUID, id_conversacion: uuid.UUID, texto: str
) -> list[Evento]:
    texto = texto.lower()
    if "bloque" in texto:
        return await _respuesta_bloqueo(db, id_cliente, id_conversacion)
    if "asesor" in texto or "humano" in texto:
        return _respuesta_derivacion()
    return _respuesta_saldo()


@router.post(
    "/conversaciones", response_model=ConversacionSalida, status_code=status.HTTP_201_CREATED
)
async def crear_conversacion(
    cliente: Cliente = Depends(usuario_actual), db: AsyncSession = Depends(get_db)
) -> ConversacionSalida:
    return await conversaciones.crear_conversacion(db, cliente.id_cliente)


@router.post("/conversaciones/{id_conversacion}/mensajes")
async def enviar_mensaje(
    id_conversacion: uuid.UUID,
    datos: MensajeCrear,
    request: Request,
    cliente: Cliente = Depends(usuario_actual),
    db: AsyncSession = Depends(get_db),
) -> EventSourceResponse:
    await conversaciones.conversacion_del_cliente(db, cliente.id_cliente, id_conversacion)
    eventos = await _elegir_respuesta(db, cliente.id_cliente, id_conversacion, datos.contenido)
    trace_id = request.state.trace_id

    async def generar() -> AsyncIterator[Evento]:
        meta = json.loads(eventos[0]["data"]) | {"trace_id": trace_id}
        yield _evento("meta", meta)
        for evento in eventos[1:]:
            yield evento
        yield _evento("done", {"latencia_ms": 42})

    return EventSourceResponse(generar())


@router.post("/acciones/{id_accion}/confirmar", response_model=AccionSalida)
async def confirmar_accion(
    id_accion: uuid.UUID,
    datos: PruebaMFA,
    request: Request,
    cliente: Cliente = Depends(usuario_actual),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> AccionSalida:
    """Huella o TOTP → ejecuta la acción. 404 si no es del cliente, 409 si ya se confirmó,
    se rechazó o venció (5 min), 403 si el step-up falla."""
    return await acciones.ejecutar_accion(
        db,
        redis,
        cliente.id_cliente,
        id_accion,
        datos,
        request.state.trace_id,
        request.client.host if request.client else None,
    )


@router.get("/conversaciones/{id_conversacion}", response_model=ConversacionDetalleSalida)
async def obtener_conversacion(
    id_conversacion: uuid.UUID,
    cliente: Cliente = Depends(usuario_actual),
    db: AsyncSession = Depends(get_db),
) -> ConversacionDetalleSalida:
    return await conversaciones.historial(db, cliente.id_cliente, id_conversacion)
