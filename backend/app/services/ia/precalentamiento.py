"""Precalentamiento (RNF-01, sección 5): al iniciar el backend y tras un cambio Blue-Green.

1. Carga el modelo activo en la GPU: evita el arranque en frío (5-7 s medidos) en la primera
   pregunta real.
2. Genera y guarda en la caché las preguntas informativas más frecuentes: en la demo, una
   pregunta larga frecuente responde completa al instante.

Corre en segundo plano: no retrasa el arranque. Si Ollama no está, no pasa nada (se reintenta
en el próximo arranque).
"""

import asyncio

from redis.asyncio import Redis

from app.database import SesionLocal
from app.services.ia import cache
from app.services.ia.embeddings import ModeloEmbeddings
from app.services.ia.llm import RESPUESTA_SIN_MODELO, FabricaLLM
from app.services.ia.modelos import modelo_activo
from app.services.ia.orquestador import SISTEMA_PRODUCTOS, clave_de_modelo, consulta_de_cache

PREGUNTAS_FRECUENTES = [
    "¿Qué tasa paga el plazo fijo a 180 días?",
    "¿Qué tasa paga el plazo fijo a 360 días?",
    "¿Cuál es la TEA de la cuenta de ahorros?",
    "¿Qué es la TREA?",
    "¿Cobran mantenimiento en la cuenta de ahorros?",
    "¿Cuánto cuesta la tarjeta de débito?",
    "¿Qué comisión cobran por una transferencia interbancaria?",
    "¿Cuál es el límite diario para transferencias por la app?",
    "¿Qué requisitos piden para abrir una cuenta de ahorros?",
    "¿Qué requisitos piden para abrir una cuenta en dólares?",
    "¿Qué requisitos piden para un préstamo personal?",
    "¿Cuál es el horario de atención de las agencias?",
    "¿Atienden los sábados?",
    "¿Puedo depositar mi CTS en el banco?",
    "¿Qué beneficios tiene la cuenta sueldo?",
    "¿Qué es el CCI y para qué sirve?",
    "¿Cómo solicito una tarjeta de crédito?",
    "¿Cuál es el tipo de cambio de hoy?",
    "¿Qué hago si olvidé mi clave?",
    "¿Cómo activo el token digital?",
]


async def precalentar(fabrica: FabricaLLM, embeddings: ModeloEmbeddings, redis: Redis) -> int:
    """Devuelve cuántas respuestas nuevas guardó en la caché."""
    async with SesionLocal() as db:
        modelo = await modelo_activo(db)
    if modelo is None:
        return 0
    llm, clave = fabrica(modelo.nombre), clave_de_modelo(modelo)
    guardadas = 0
    for pregunta in PREGUNTAS_FRECUENTES:
        consulta = await consulta_de_cache(embeddings, clave, pregunta)
        if consulta is None or await cache.buscar(redis, consulta) is not None:
            continue
        respuesta = "".join([f async for f in llm.generar(SISTEMA_PRODUCTOS, pregunta)])
        if respuesta.strip() and respuesta != RESPUESTA_SIN_MODELO:
            await cache.guardar(redis, consulta, respuesta)
            guardadas += 1
    return guardadas


_tareas: set[asyncio.Task] = set()


def precalentar_en_segundo_plano(
    fabrica: FabricaLLM, embeddings: ModeloEmbeddings, redis: Redis
) -> asyncio.Task:
    tarea = asyncio.create_task(precalentar(fabrica, embeddings, redis))
    _tareas.add(tarea)  # referencia fuerte: si no, el recolector podría cancelarla
    tarea.add_done_callback(_tareas.discard)
    return tarea
