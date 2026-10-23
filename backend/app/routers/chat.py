"""Chat con el asistente: conversaciones, mensajes en streaming SSE y confirmación de acciones.

Eventos SSE (sección 9): meta, token, accion, derivar, done. Ver services/ia/orquestador.py.
"""

import uuid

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
from app.services import acciones, conversaciones
from app.services.ia import orquestador
from app.services.ia.embeddings import ModeloEmbeddings, obtener_embeddings
from app.services.ia.llm import FabricaLLM, obtener_fabrica_llm

router = APIRouter(prefix="/chat", tags=["chat"])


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
    fabrica: FabricaLLM = Depends(obtener_fabrica_llm),
    embeddings: ModeloEmbeddings = Depends(obtener_embeddings),
    redis: Redis = Depends(get_redis),
) -> EventSourceResponse:
    """Responde en streaming SSE. `entidades` lleva los valores reales que la app enmascaró."""
    inicio = request.state.inicio  # lo fija TraceIdMiddleware al entrar la petición
    await conversaciones.conversacion_del_cliente(db, cliente.id_cliente, id_conversacion)
    # La sesión de la petición sigue abierta mientras dura el streaming: se libera la conexión
    # ya, porque el orquestador usa la suya. Sin esto, 50 chats a la vez agotan el pool (RNF-04).
    await db.close()
    entrada = orquestador.EntradaChat(
        id_cliente=cliente.id_cliente,
        id_conversacion=id_conversacion,
        contenido=datos.contenido,
        entidades=datos.entidades,
        trace_id=request.state.trace_id,
        inicio=inicio,
    )
    servicios = orquestador.Servicios(fabrica, embeddings, redis)
    return EventSourceResponse(orquestador.atender(entrada, servicios))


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
