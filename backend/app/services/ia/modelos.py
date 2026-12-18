"""Registro Blue-Green del modelo de IA (RNF-04: cambiar el modelo con 0 conversaciones cortadas).

- Las conversaciones nuevas usan el modelo ACTIVO; las que están en curso terminan con el modelo
  con el que empezaron (drenado: ver `orquestador.modelo_de_la_conversacion`).
- `activar` corre primero una prueba de humo contra el modelo destino (de paso lo precalienta):
  si falla, no cambia nada (503). Volver al azul es la misma llamada (reversión inmediata).
- El cambio es atómico: dentro de una transacción se apaga el activo y se enciende el nuevo; el
  índice único parcial `uq_modelo_ia_un_activo` garantiza que nunca haya dos activos.
"""

import asyncio
import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conversacion, ModeloIA
from app.schemas.admin import ModeloSalida
from app.services.errores import NegocioError, NoEncontradoError
from app.services.ia.clasificador import INTENCIONES
from app.services.ia.llm import RESPUESTA_SIN_MODELO, FabricaLLM, ModeloLenguaje

TIEMPO_MAXIMO_HUMO_S = 60
PREGUNTA_HUMO = "¿Qué requisitos piden para abrir una cuenta de ahorros?"
SISTEMA_HUMO = "Responde en una sola oración, en español."


class PruebaDeHumoFallidaError(NegocioError):
    status_code = 503


async def listar(db: AsyncSession) -> list[ModeloSalida]:
    modelos = await db.scalars(select(ModeloIA).order_by(ModeloIA.color))
    return [ModeloSalida.model_validate(m) for m in modelos]


async def modelo_activo(db: AsyncSession) -> ModeloIA | None:
    return await db.scalar(select(ModeloIA).where(ModeloIA.activo.is_(True)))


async def modelo_para_conversacion(db: AsyncSession, id_conversacion: uuid.UUID) -> ModeloIA:
    """Firma de la sección 11 (interfaz entre los dos backends)."""
    return await db.scalar(
        select(ModeloIA)
        .join(Conversacion, Conversacion.id_modelo == ModeloIA.id_modelo)
        .where(Conversacion.id_conversacion == id_conversacion)
    )


async def _humo(llm: ModeloLenguaje) -> str | None:
    """None si el modelo responde bien; si no, el motivo."""
    clasificacion = await llm.clasificar(PREGUNTA_HUMO)
    if clasificacion.get("intencion") not in INTENCIONES:
        return "la clasificación no devolvió una intención válida"
    texto = "".join([f async for f in llm.generar(SISTEMA_HUMO, PREGUNTA_HUMO)]).strip()
    if not texto or texto == RESPUESTA_SIN_MODELO:
        return "el modelo no generó texto"
    return None


async def prueba_de_humo(llm: ModeloLenguaje) -> None:
    try:
        motivo = await asyncio.wait_for(_humo(llm), TIEMPO_MAXIMO_HUMO_S)
    except TimeoutError:
        motivo = f"no respondió en {TIEMPO_MAXIMO_HUMO_S} s"
    if motivo:
        raise PruebaDeHumoFallidaError(f"Prueba de humo fallida: {motivo}. No se cambió el modelo")


async def activar(db: AsyncSession, fabrica: FabricaLLM, id_modelo: uuid.UUID) -> ModeloIA:
    """Devuelve el modelo activado (el llamador hace commit)."""
    modelo = await db.get(ModeloIA, id_modelo)
    if modelo is None:
        raise NoEncontradoError("Modelo no encontrado")
    if modelo.activo:
        return modelo
    await prueba_de_humo(fabrica(modelo.nombre))
    await db.execute(update(ModeloIA).where(ModeloIA.activo.is_(True)).values(activo=False))
    await db.execute(update(ModeloIA).where(ModeloIA.id_modelo == id_modelo).values(activo=True))
    await db.refresh(modelo)
    return modelo
