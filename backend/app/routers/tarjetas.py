"""MOCK capa 1: tarjetas y bloqueo. Se reemplaza en la capa 3."""

import uuid

from fastapi import APIRouter, HTTPException, status

from app import mocks
from app.schemas.tarjetas import BloqueoCrear, TarjetaSalida

router = APIRouter(prefix="/tarjetas", tags=["tarjetas"])


@router.get("", response_model=list[TarjetaSalida])
async def listar_tarjetas() -> list[TarjetaSalida]:
    return mocks.TARJETAS


@router.post("/{id_tarjeta}/bloqueo", response_model=TarjetaSalida)
async def bloquear_tarjeta(id_tarjeta: uuid.UUID, datos: BloqueoCrear) -> TarjetaSalida:
    tarjeta = next((t for t in mocks.TARJETAS if t.id_tarjeta == id_tarjeta), None)
    if tarjeta is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarjeta no encontrada")
    return tarjeta.model_copy(update={"estado": datos.tipo})
