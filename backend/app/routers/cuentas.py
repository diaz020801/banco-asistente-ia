"""MOCK capa 1: posición consolidada y movimientos. Se reemplaza en la capa 3."""

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, status

from app import mocks
from app.schemas.cuentas import MovimientoSalida, PosicionSalida

router = APIRouter(prefix="/cuentas", tags=["cuentas"])


@router.get("", response_model=PosicionSalida)
async def obtener_posicion() -> PosicionSalida:
    return mocks.POSICION


@router.get("/{id_cuenta}/movimientos", response_model=list[MovimientoSalida])
async def obtener_movimientos(
    id_cuenta: uuid.UUID,
    limite: int = Query(default=20, ge=1, le=100),
    desde: datetime | None = None,
) -> list[MovimientoSalida]:
    if id_cuenta not in mocks.MOVIMIENTOS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cuenta no encontrada")
    movimientos = [m for m in mocks.MOVIMIENTOS[id_cuenta] if desde is None or m.fecha >= desde]
    return movimientos[:limite]
