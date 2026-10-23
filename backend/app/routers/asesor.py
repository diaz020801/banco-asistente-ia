"""MOCK capa 1: bandeja del asesor humano. Se reemplaza en la capa 6."""

import uuid

from fastapi import APIRouter, HTTPException, status

from app import mocks
from app.schemas.asesor import DerivacionSalida, MensajeAsesorCrear
from app.schemas.chat import MensajeSalida

router = APIRouter(prefix="/asesor", tags=["asesor"])


@router.get("/derivaciones", response_model=list[DerivacionSalida])
async def listar_derivaciones() -> list[DerivacionSalida]:
    return mocks.DERIVACIONES


@router.post(
    "/derivaciones/{id_derivacion}/mensajes",
    response_model=MensajeSalida,
    status_code=status.HTTP_201_CREATED,
)
async def responder_derivacion(
    id_derivacion: uuid.UUID, datos: MensajeAsesorCrear
) -> MensajeSalida:
    if id_derivacion != mocks.ID_DERIVACION:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Derivación no encontrada")
    return MensajeSalida(
        id_mensaje=uuid.uuid4(),
        rol="asesor",
        contenido_enmascarado=datos.contenido,
        fecha=mocks.AHORA,
    )
