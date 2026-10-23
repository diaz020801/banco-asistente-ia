"""Tarjetas del cliente de la sesión y su bloqueo con step-up (B1-09)."""

import uuid

from fastapi import APIRouter, Depends, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Cliente
from app.redis_cliente import get_redis
from app.schemas.tarjetas import BloqueoCrear, TarjetaSalida
from app.seguridad.biometria import proposito_bloqueo
from app.seguridad.dependencias import usuario_actual
from app.services import tarjetas
from app.services.bitacora import registrar_evento
from app.services.step_up import verificar_step_up

router = APIRouter(prefix="/tarjetas", tags=["tarjetas"])


@router.get("", response_model=list[TarjetaSalida])
async def listar_tarjetas(
    cliente: Cliente = Depends(usuario_actual), db: AsyncSession = Depends(get_db)
) -> list[TarjetaSalida]:
    return await tarjetas.listar_tarjetas(db, cliente.id_cliente)


@router.post("/{id_tarjeta}/bloqueo", response_model=TarjetaSalida)
async def bloquear_tarjeta(
    id_tarjeta: uuid.UUID,
    datos: BloqueoCrear,
    request: Request,
    cliente: Cliente = Depends(usuario_actual),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> TarjetaSalida:
    """Requiere step-up (TOTP). 403 si el código es incorrecto, 409 si ya está bloqueada."""
    proposito = proposito_bloqueo(id_tarjeta, datos.tipo)
    await verificar_step_up(db, redis, cliente.id_cliente, datos.step_up, proposito)
    tarjeta, anterior = await tarjetas.bloquear_tarjeta(
        db, cliente.id_cliente, id_tarjeta, datos.tipo
    )
    registrar_evento(
        db,
        cliente.id_cliente,
        "bloquear_tarjeta",
        {
            "id_tarjeta": str(id_tarjeta),
            "estado_anterior": anterior,
            "estado_nuevo": tarjeta.estado,
        },
        request.state.trace_id,
        request.client.host if request.client else None,
    )
    await db.commit()
    return TarjetaSalida.model_validate(tarjeta)
