"""Bandeja del asesor humano (B2-12). Exige sesión y además el header `X-Asesor-Key`."""

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Cliente
from app.schemas.asesor import (
    DerivacionDetalleSalida,
    DerivacionSalida,
    EstadoDerivacion,
    MensajeAsesorCrear,
)
from app.schemas.chat import MensajeSalida
from app.seguridad.dependencias import asesor_actual
from app.services import asesor
from app.services.bitacora import registrar_evento

router = APIRouter(prefix="/asesor", tags=["asesor"])


def _registrar(db, quien: Cliente, accion: str, id_derivacion, request: Request) -> None:
    registrar_evento(
        db,
        quien.id_cliente,
        accion,
        {"id_derivacion": str(id_derivacion)},
        request.state.trace_id,
        request.client.host if request.client else None,
    )


@router.get("/derivaciones", response_model=list[DerivacionDetalleSalida])
async def listar_derivaciones(
    estado: EstadoDerivacion | None = Query(default=None),
    _: Cliente = Depends(asesor_actual),
    db: AsyncSession = Depends(get_db),
) -> list[DerivacionDetalleSalida]:
    """Sin `estado`: las abiertas (pendientes y atendidas), con el historial enmascarado."""
    return await asesor.bandeja(db, estado)


@router.post(
    "/derivaciones/{id_derivacion}/mensajes",
    response_model=MensajeSalida,
    status_code=status.HTTP_201_CREATED,
)
async def responder_derivacion(
    id_derivacion: uuid.UUID,
    datos: MensajeAsesorCrear,
    request: Request,
    quien: Cliente = Depends(asesor_actual),
    db: AsyncSession = Depends(get_db),
) -> MensajeSalida:
    """El cliente lo ve en su historial. 409 si la derivación ya se cerró."""
    _registrar(db, quien, "asesor_responde", id_derivacion, request)
    return await asesor.responder(db, id_derivacion, datos.contenido, request.state.trace_id)


@router.post("/derivaciones/{id_derivacion}/cerrar", response_model=DerivacionSalida)
async def cerrar_derivacion(
    id_derivacion: uuid.UUID,
    request: Request,
    quien: Cliente = Depends(asesor_actual),
    db: AsyncSession = Depends(get_db),
) -> DerivacionSalida:
    """La conversación vuelve al asistente. 409 si ya estaba cerrada."""
    _registrar(db, quien, "asesor_cierra", id_derivacion, request)
    return await asesor.cerrar(db, id_derivacion)
