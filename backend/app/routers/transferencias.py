"""MOCK capa 1: transferencias. Se reemplaza en la capa 3 (idempotencia real y FOR UPDATE)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query, status

from app import mocks
from app.schemas.transferencias import CCI, TitularSalida, TransferenciaCrear, TransferenciaSalida

router = APIRouter(prefix="/transferencias", tags=["transferencias"])


@router.get("/titular", response_model=TitularSalida)
async def obtener_titular(cci: Annotated[CCI, Query()]) -> TitularSalida:
    return TitularSalida(cci=cci, titular="Ana M*** R***")


@router.post("", response_model=TransferenciaSalida, status_code=status.HTTP_201_CREATED)
async def crear_transferencia(
    datos: TransferenciaCrear,
    x_idempotency_key: Annotated[str, Header(min_length=8, max_length=100)],
) -> TransferenciaSalida:
    cuenta = next((c for c in mocks.CUENTAS if c.id_cuenta == datos.id_cuenta_origen), None)
    if cuenta is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cuenta de origen no encontrada")
    if datos.monto > cuenta.saldo:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Saldo insuficiente")
    return TransferenciaSalida(
        id_transferencia=uuid.uuid4(),
        estado="completada",
        monto=datos.monto,
        moneda=datos.moneda,
        titular_destino="Ana M*** R***",
        saldo_resultante=cuenta.saldo - datos.monto,
        fecha=mocks.AHORA,
    )
