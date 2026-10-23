"""MOCK capa 1: registro Blue-Green del modelo (RNF-04). Se reemplaza en la capa 7."""

import uuid

from fastapi import APIRouter, HTTPException, status

from app import mocks
from app.schemas.admin import ModeloSalida

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/modelos", response_model=list[ModeloSalida])
async def listar_modelos() -> list[ModeloSalida]:
    return mocks.MODELOS


@router.post("/modelos/{id_modelo}/activar", response_model=ModeloSalida)
async def activar_modelo(id_modelo: uuid.UUID) -> ModeloSalida:
    modelo = next((m for m in mocks.MODELOS if m.id_modelo == id_modelo), None)
    if modelo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Modelo no encontrado")
    return modelo.model_copy(update={"activo": True})
