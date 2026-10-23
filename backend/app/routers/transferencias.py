"""Transferencias entre cuentas del banco con idempotencia y step-up (B1-10)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Cliente
from app.redis_cliente import get_redis
from app.schemas.transferencias import CCI, TitularSalida, TransferenciaCrear, TransferenciaSalida
from app.seguridad.biometria import proposito_transferencia
from app.seguridad.dependencias import usuario_actual
from app.services import transferencias
from app.services.bitacora import registrar_evento
from app.services.step_up import verificar_step_up

router = APIRouter(prefix="/transferencias", tags=["transferencias"])


@router.get("/titular", response_model=TitularSalida)
async def obtener_titular(
    cci: Annotated[CCI, Query()], db: AsyncSession = Depends(get_db)
) -> TitularSalida:
    """Nombre parcialmente oculto del titular, para que el cliente confirme el destino."""
    return await transferencias.titular_por_cci(db, cci)


@router.post("", response_model=TransferenciaSalida, status_code=status.HTTP_201_CREATED)
async def crear_transferencia(
    datos: TransferenciaCrear,
    request: Request,
    x_idempotency_key: Annotated[str, Header(min_length=8, max_length=100)],
    cliente: Cliente = Depends(usuario_actual),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> TransferenciaSalida:
    """409 (con `id_transferencia`) si la clave de idempotencia ya se usó; 403 si el step-up
    falla; 400 por saldo insuficiente, misma cuenta o monedas distintas; 404 si una cuenta no
    existe o el origen no es del cliente."""
    await transferencias.verificar_idempotencia(db, cliente.id_cliente, x_idempotency_key)
    proposito = proposito_transferencia(
        datos.id_cuenta_origen, datos.cci_destino, datos.cuenta_destino, datos.monto, datos.moneda
    )
    await verificar_step_up(db, redis, cliente.id_cliente, datos.step_up, proposito)
    resultado = await transferencias.transferir(db, cliente.id_cliente, datos, x_idempotency_key)
    transferencia = resultado.transferencia
    registrar_evento(
        db,
        cliente.id_cliente,
        "transferir",
        {
            "id_transferencia": str(transferencia.id_transferencia),
            "id_cuenta_origen": str(transferencia.id_cuenta_origen),
            "monto": str(transferencia.monto),
            "moneda": transferencia.moneda,
        },
        request.state.trace_id,
        request.client.host if request.client else None,
    )
    await db.commit()
    return TransferenciaSalida(
        id_transferencia=transferencia.id_transferencia,
        estado=transferencia.estado,
        monto=transferencia.monto,
        moneda=transferencia.moneda,
        titular_destino=transferencia.titular_destino,
        saldo_resultante=resultado.saldo_resultante,
        fecha=transferencia.created_at,
    )
