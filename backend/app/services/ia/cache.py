"""Caché semántica de respuestas informativas (RNF-01): lo repetido no pasa por el modelo.

Decisión (23/10/2026): Redis normal y la similitud coseno se calcula en la aplicación (numpy).
Con cientos de entradas recorrerlas toma < 1 ms; Redis Stack no aporta a esta escala.

Reglas:
- Solo respuestas informativas del modelo. Nunca saldos, movimientos, acciones ni derivaciones.
- No se cachea una pregunta con marcadores de datos personales ([DNI_1]…).
- Hay acierto solo si la similitud ≥ umbral (0.92) Y la FIRMA de entidades es idéntica: los
  números con su unidad y la moneda deben coincidir ("plazo fijo a 180 días" ≠ "a 360 días").
- La clave incluye color y versión del modelo y la versión de los documentos del RAG: el cambio
  Blue-Green o una recarga de documentos invalida la caché sola.
- Cada entrada vence a las 24 h; si hay más de 500, se descartan las más antiguas.
"""

import json
import re
import time
import uuid
from dataclasses import dataclass

import numpy as np
from redis.asyncio import Redis

from app.config import get_settings
from app.services.ia.clasificador import sin_tildes

PREFIJO = "cache:informativa"
MARCADOR = re.compile(r"\[[A-Z]+_\d+\]")
NUMERO_CON_UNIDAD = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(%|por ciento|dias?|meses|mes|anos?|soles?|dolares?|usd|s/)?"
)
MONEDAS = [
    (re.compile(r"\bsoles?\b|s/"), "PEN"),
    (re.compile(r"\bdolares?\b|\busd\b|\$"), "USD"),
]


@dataclass(frozen=True)
class Consulta:
    """Lo que se calcula una vez por pregunta y sirve para buscar y para guardar."""

    modelo: str  # "azul:1.0"
    texto: str
    firma: str
    vector: list[float]


def es_cacheable(texto_enmascarado: str) -> bool:
    return MARCADOR.search(texto_enmascarado) is None


def firma_entidades(texto: str) -> str:
    """Números (con su unidad) y moneda de la pregunta, ordenados."""
    base = sin_tildes(texto.lower())
    numeros = [
        f"{valor.replace(',', '.')}{(unidad or '').strip()[:3]}"
        for valor, unidad in NUMERO_CON_UNIDAD.findall(base)
    ]
    monedas = {moneda for patron, moneda in MONEDAS if patron.search(base)}
    return "|".join(sorted(numeros)) + "#" + "|".join(sorted(monedas))


def _claves(modelo: str) -> tuple[str, str]:
    return f"{PREFIJO}:{modelo}:indice", f"{PREFIJO}:{modelo}:e:"


def _similitud(a: list[float], b: list[float]) -> float:
    va, vb = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    norma = float(np.linalg.norm(va) * np.linalg.norm(vb)) or 1.0
    return float(va @ vb) / norma


async def _entradas(redis: Redis, modelo: str) -> list[dict]:
    indice, prefijo = _claves(modelo)
    ids = await redis.zrange(indice, 0, -1)
    if not ids:
        return []
    valores = await redis.mget([f"{prefijo}{i}" for i in ids])
    vencidas = [i for i, v in zip(ids, valores, strict=True) if v is None]
    if vencidas:
        await redis.zrem(indice, *vencidas)
    return [json.loads(v) for v in valores if v is not None]


@dataclass(frozen=True)
class Acierto:
    respuesta: str
    fuentes: list[str]


async def buscar(redis: Redis, consulta: Consulta) -> Acierto | None:
    umbral = get_settings().cache_umbral
    mejor, encontrada = umbral, None
    for entrada in await _entradas(redis, consulta.modelo):
        if entrada["firma"] != consulta.firma:
            continue
        similitud = _similitud(consulta.vector, entrada["vector"])
        if similitud >= mejor:
            mejor, encontrada = similitud, entrada
    if encontrada is None:
        return None
    return Acierto(encontrada["respuesta"], encontrada.get("fuentes", []))


async def guardar(
    redis: Redis, consulta: Consulta, respuesta: str, fuentes: list[str] | None = None
) -> None:
    ajustes = get_settings()
    indice, prefijo = _claves(consulta.modelo)
    id_entrada = uuid.uuid4().hex
    entrada = {
        "texto": consulta.texto,
        "firma": consulta.firma,
        "vector": consulta.vector,
        "respuesta": respuesta,
        "fuentes": fuentes or [],
    }
    await redis.set(f"{prefijo}{id_entrada}", json.dumps(entrada), ex=ajustes.cache_ttl_s)
    await redis.zadd(indice, {id_entrada: time.time()})
    sobrantes = await redis.zcard(indice) - ajustes.cache_max_entradas
    if sobrantes > 0:
        for viejo, _ in await redis.zpopmin(indice, sobrantes):
            await redis.delete(f"{prefijo}{viejo}")
