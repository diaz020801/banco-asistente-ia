"""Administración del modelo de IA: cambio Blue-Green (RNF-04).

Exige sesión y además el header `X-Admin-Key` (ver `admin_actual`).
"""

import uuid

from fastapi import APIRouter, Depends, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import Cliente
from app.redis_cliente import get_redis
from app.schemas.admin import ModeloSalida
from app.seguridad.dependencias import admin_actual
from app.services.bitacora import registrar_evento
from app.services.ia import modelos
from app.services.ia.embeddings import ModeloEmbeddings, obtener_embeddings
from app.services.ia.llm import FabricaLLM, obtener_fabrica_llm
from app.services.ia.precalentamiento import precalentar_en_segundo_plano

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/modelos", response_model=list[ModeloSalida])
async def listar_modelos(
    _: Cliente = Depends(admin_actual), db: AsyncSession = Depends(get_db)
) -> list[ModeloSalida]:
    return await modelos.listar(db)


@router.post("/modelos/{id_modelo}/activar", response_model=ModeloSalida)
async def activar_modelo(
    id_modelo: uuid.UUID,
    request: Request,
    admin: Cliente = Depends(admin_actual),
    db: AsyncSession = Depends(get_db),
    fabrica: FabricaLLM = Depends(obtener_fabrica_llm),
    embeddings: ModeloEmbeddings = Depends(obtener_embeddings),
    redis: Redis = Depends(get_redis),
) -> ModeloSalida:
    """Prueba de humo → cambio atómico. Las conversaciones en curso terminan con su modelo;
    las nuevas usan este. 503 si la prueba de humo falla (no se cambia nada). Después se
    precalienta la caché del modelo nuevo en segundo plano."""
    anterior = await modelos.modelo_activo(db)
    modelo = await modelos.activar(db, fabrica, id_modelo)
    registrar_evento(
        db,
        admin.id_cliente,
        "activar_modelo",
        {
            "anterior": anterior.color if anterior else None,
            "nuevo": modelo.color,
            "version": modelo.version,
        },
        request.state.trace_id,
        request.client.host if request.client else None,
    )
    await db.commit()
    if get_settings().precalentar:
        precalentar_en_segundo_plano(fabrica, embeddings, redis)
    return ModeloSalida.model_validate(modelo)
