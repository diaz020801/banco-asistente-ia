"""Conversaciones del chat: creación con el modelo activo (RNF-04) e historial enmascarado."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conversacion, Mensaje, ModeloIA
from app.schemas.chat import (
    ConversacionDetalleSalida,
    ConversacionSalida,
    MensajeSalida,
    ModeloResumen,
)
from app.services.errores import NegocioError, NoEncontradoError


class SinModeloActivoError(NegocioError):
    status_code = 503


async def crear_conversacion(db: AsyncSession, id_cliente: uuid.UUID) -> ConversacionSalida:
    """La conversación guarda con qué modelo empezó: termina con ese aunque se cambie (RNF-04)."""
    modelo = await db.scalar(select(ModeloIA).where(ModeloIA.activo.is_(True)))
    if modelo is None:
        raise SinModeloActivoError("No hay un modelo de IA activo")
    conversacion = Conversacion(id_cliente=id_cliente, id_modelo=modelo.id_modelo)
    db.add(conversacion)
    await db.commit()
    return ConversacionSalida(
        id_conversacion=conversacion.id_conversacion,
        estado=conversacion.estado,
        modelo=ModeloResumen.model_validate(modelo),
    )


async def conversacion_del_cliente(
    db: AsyncSession, id_cliente: uuid.UUID, id_conversacion: uuid.UUID
) -> Conversacion:
    conversacion = await db.scalar(
        select(Conversacion).where(
            Conversacion.id_conversacion == id_conversacion,
            Conversacion.id_cliente == id_cliente,
        )
    )
    if conversacion is None:
        raise NoEncontradoError("Conversación no encontrada")
    return conversacion


async def historial(
    db: AsyncSession, id_cliente: uuid.UUID, id_conversacion: uuid.UUID
) -> ConversacionDetalleSalida:
    conversacion = await conversacion_del_cliente(db, id_cliente, id_conversacion)
    modelo = await db.get(ModeloIA, conversacion.id_modelo)
    mensajes = await db.scalars(
        select(Mensaje)
        .where(Mensaje.id_conversacion == id_conversacion)
        .order_by(Mensaje.created_at)
    )
    return ConversacionDetalleSalida(
        id_conversacion=conversacion.id_conversacion,
        estado=conversacion.estado,
        modelo=ModeloResumen.model_validate(modelo),
        mensajes=[MensajeSalida.model_validate(m) for m in mensajes],
    )
