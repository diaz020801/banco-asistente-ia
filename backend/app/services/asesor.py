"""Bandeja del asesor humano (B2-12): conversaciones derivadas por confianza < 0.80 (RNF-05).

- La conversación derivada ya no pasa por la IA: el cliente sigue escribiendo y el asesor
  responde desde aquí. El cliente ve las respuestas en su historial (GET /chat/conversaciones/{id}).
- Todo lo que se guarda pasa por el enmascarado, también lo que escribe el asesor (RNF-02).
- Al cerrar, la conversación vuelve al asistente.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conversacion, Derivacion, Mensaje
from app.schemas.asesor import DerivacionDetalleSalida, DerivacionSalida
from app.schemas.chat import MensajeSalida
from app.services.errores import ConflictoError, NoEncontradoError
from app.services.ia.enmascarado import enmascarar

ABIERTAS = ("pendiente", "atendida")


async def bandeja(db: AsyncSession, estado: str | None = None) -> list[DerivacionDetalleSalida]:
    """Sin filtro: las abiertas (pendientes y atendidas), de la más antigua a la más reciente."""
    estados = (estado,) if estado else ABIERTAS
    derivaciones = await db.scalars(
        select(Derivacion).where(Derivacion.estado.in_(estados)).order_by(Derivacion.created_at)
    )
    resultado = []
    for derivacion in derivaciones:
        mensajes = await db.scalars(
            select(Mensaje)
            .where(Mensaje.id_conversacion == derivacion.id_conversacion)
            .order_by(Mensaje.created_at)
        )
        base = DerivacionSalida.model_validate(derivacion).model_dump()
        detalle = [MensajeSalida.model_validate(m) for m in mensajes]
        resultado.append(DerivacionDetalleSalida(**base, mensajes=detalle))
    return resultado


async def _derivacion_abierta(db: AsyncSession, id_derivacion: uuid.UUID) -> Derivacion:
    derivacion = await db.get(Derivacion, id_derivacion, with_for_update=True)
    if derivacion is None:
        raise NoEncontradoError("Derivación no encontrada")
    if derivacion.estado == "cerrada":
        raise ConflictoError("La derivación ya está cerrada")
    return derivacion


async def responder(
    db: AsyncSession, id_derivacion: uuid.UUID, contenido: str, trace_id: str | None = None
) -> MensajeSalida:
    derivacion = await _derivacion_abierta(db, id_derivacion)
    mensaje = Mensaje(
        id_conversacion=derivacion.id_conversacion,
        rol="asesor",
        contenido_enmascarado=enmascarar(contenido).texto,
        origen="asesor",
        trace_id=trace_id,
    )
    db.add(mensaje)
    derivacion.estado = "atendida"
    await db.commit()
    return MensajeSalida.model_validate(mensaje)


async def cerrar(db: AsyncSession, id_derivacion: uuid.UUID) -> DerivacionSalida:
    derivacion = await _derivacion_abierta(db, id_derivacion)
    derivacion.estado = "cerrada"
    conversacion = await db.get(Conversacion, derivacion.id_conversacion)
    conversacion.estado = "activa"
    await db.commit()
    return DerivacionSalida.model_validate(derivacion)
