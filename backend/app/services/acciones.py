"""Acciones pendientes: lo que el asistente PROPONE y el cliente confirma con step-up (B1-11).

La IA nunca ejecuta: crea una acción pendiente. Solo `ejecutar_accion`, tras el TOTP del cliente,
llama a los mismos servicios bancarios que usan los endpoints normales.

Orden de `ejecutar_accion`:
  1. Revisión previa sin bloqueo (404 / 409 / vencida) para no gastar el TOTP en vano.
  2. Step-up (hace commit de los intentos).
  3. FOR UPDATE de la acción y nueva revisión del estado: dos confirmaciones simultáneas no
     pueden ejecutarla dos veces.
  4. Ejecución + estado `confirmada` + bitácora, en una sola transacción.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.logs import log
from app.models import AccionPendiente, Conversacion
from app.schemas.chat import AccionSalida
from app.schemas.comunes import PruebaMFA
from app.schemas.transferencias import TransferenciaCrear
from app.seguridad.biometria import proposito_accion
from app.services import tarjetas, transferencias
from app.services.bitacora import registrar_evento
from app.services.errores import ConflictoError, NegocioError, NoEncontradoError
from app.services.step_up import verificar_step_up

VIDA_ACCION = timedelta(minutes=5)


async def crear_accion_pendiente(
    db: AsyncSession, id_conversacion: uuid.UUID, tipo: str, datos: dict[str, Any]
) -> AccionPendiente:
    """Agrega la acción a la transacción en curso (el llamador hace commit)."""
    accion = AccionPendiente(
        id_conversacion=id_conversacion,
        tipo=tipo,
        datos_json=datos,
        expira_en=datetime.now(UTC) + VIDA_ACCION,
    )
    db.add(accion)
    await db.flush()
    return accion


async def _accion_del_cliente(
    db: AsyncSession, id_cliente: uuid.UUID, id_accion: uuid.UUID, bloquear: bool = False
) -> AccionPendiente:
    consulta = (
        select(AccionPendiente)
        .join(Conversacion, Conversacion.id_conversacion == AccionPendiente.id_conversacion)
        .where(AccionPendiente.id_accion == id_accion, Conversacion.id_cliente == id_cliente)
        .execution_options(populate_existing=True)
    )
    if bloquear:
        consulta = consulta.with_for_update(of=AccionPendiente)
    accion = await db.scalar(consulta)
    if accion is None:
        raise NoEncontradoError("Acción no encontrada")
    return accion


async def _verificar_vigente(db: AsyncSession, accion: AccionPendiente) -> None:
    if accion.estado != "pendiente":
        raise ConflictoError(f"La acción ya está {accion.estado}")
    if accion.expira_en <= datetime.now(UTC):
        accion.estado = "expirada"
        await db.commit()
        raise ConflictoError("La acción venció: pídela de nuevo al asistente")


async def _ejecutar_bloqueo(
    db: AsyncSession, id_cliente: uuid.UUID, accion: AccionPendiente
) -> dict[str, Any]:
    datos = accion.datos_json
    tarjeta, _ = await tarjetas.bloquear_tarjeta(
        db, id_cliente, uuid.UUID(datos["id_tarjeta"]), datos["tipo"]
    )
    return {"ultimos4": tarjeta.ultimos4, "estado_tarjeta": tarjeta.estado}


async def _ejecutar_transferencia(
    db: AsyncSession, id_cliente: uuid.UUID, accion: AccionPendiente, prueba: PruebaMFA
) -> dict[str, Any]:
    datos = TransferenciaCrear.model_validate({**accion.datos_json, "step_up": prueba})
    # La propia acción es la clave de idempotencia: no se puede transferir dos veces.
    resultado = await transferencias.transferir(db, id_cliente, datos, f"accion:{accion.id_accion}")
    return {
        "id_transferencia": str(resultado.transferencia.id_transferencia),
        "monto": str(resultado.transferencia.monto),
        "moneda": resultado.transferencia.moneda,
        "titular_destino": resultado.transferencia.titular_destino,
        "saldo_resultante": str(resultado.saldo_resultante),
    }


async def _ejecutar(
    db: AsyncSession, id_cliente: uuid.UUID, accion: AccionPendiente, prueba: PruebaMFA
) -> dict[str, Any]:
    if accion.tipo == "bloquear_tarjeta":
        return await _ejecutar_bloqueo(db, id_cliente, accion)
    return await _ejecutar_transferencia(db, id_cliente, accion, prueba)


async def _rechazar(db: AsyncSession, id_cliente: uuid.UUID, id_accion: uuid.UUID) -> None:
    await db.rollback()
    accion = await _accion_del_cliente(db, id_cliente, id_accion)
    accion.estado = "rechazada"
    await db.commit()


async def ejecutar_accion(
    db: AsyncSession,
    redis: Redis,
    id_cliente: uuid.UUID,
    id_accion: uuid.UUID,
    prueba: PruebaMFA,
    trace_id: str | None = None,
    ip: str | None = None,
) -> AccionSalida:
    await _verificar_vigente(db, await _accion_del_cliente(db, id_cliente, id_accion))
    await verificar_step_up(db, redis, id_cliente, prueba, proposito_accion(id_accion))

    accion = await _accion_del_cliente(db, id_cliente, id_accion, bloquear=True)
    await _verificar_vigente(db, accion)
    try:
        resultado = await _ejecutar(db, id_cliente, accion, prueba)
    except NegocioError:
        # Saldo insuficiente, tarjeta ya bloqueada, etc.: la acción queda rechazada.
        await _rechazar(db, id_cliente, id_accion)
        raise
    accion.estado = "confirmada"
    registrar_evento(
        db,
        id_cliente,
        "confirmar_accion",
        {"id_accion": str(id_accion), "tipo": accion.tipo},
        trace_id,
        ip,
    )
    await db.commit()
    log.info("accion_confirmada", id_accion=str(id_accion), tipo=accion.tipo)
    return AccionSalida(
        id_accion=accion.id_accion, tipo=accion.tipo, estado=accion.estado, resultado=resultado
    )
