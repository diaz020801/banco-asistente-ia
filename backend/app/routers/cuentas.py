"""Posición consolidada y movimientos del cliente de la sesión (B1-09)."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Cliente
from app.schemas.cuentas import MovimientoSalida, PosicionSalida
from app.seguridad.dependencias import usuario_actual
from app.services import cuentas

router = APIRouter(prefix="/cuentas", tags=["cuentas"])


@router.get("", response_model=PosicionSalida)
async def obtener_posicion(
    cliente: Cliente = Depends(usuario_actual), db: AsyncSession = Depends(get_db)
) -> PosicionSalida:
    return PosicionSalida(
        nombres=cliente.nombres, cuentas=await cuentas.obtener_cuentas(db, cliente.id_cliente)
    )


@router.get("/{id_cuenta}/movimientos", response_model=list[MovimientoSalida])
async def obtener_movimientos(
    id_cuenta: uuid.UUID,
    limite: int = Query(default=20, ge=1, le=100),
    desde: datetime | None = None,
    cliente: Cliente = Depends(usuario_actual),
    db: AsyncSession = Depends(get_db),
) -> list[MovimientoSalida]:
    return await cuentas.obtener_movimientos(db, cliente.id_cliente, id_cuenta, limite, desde)
