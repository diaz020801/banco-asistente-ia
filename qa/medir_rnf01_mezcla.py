"""RNF-01 con la mezcla de la sección 5 y varios usuarios a la vez (backend real + Ollama + caché).

Mezcla por usuario: 50 % críticas (plantilla), 25 % informativas NUEVAS (modelo) y 25 %
informativas REPETIDAS (caché precalentada). Se mide hasta el primer evento `token` (ttft,
definición acordada) y el total, por tipo y en conjunto, con 1, 5 y 10 usuarios simultáneos.

Uso (PowerShell, desde backend/ con el entorno virtual activo; Docker con db y redis; Ollama con
OLLAMA_NUM_PARALLEL=4, llama3.1:8b y bge-m3):
    python ..\\qa\\medir_rnf01_mezcla.py --guardar
"""

import argparse
import asyncio
import json
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from medir_latencia_llm import (  # noqa: E402
    CRITICAS,
    PUERTO,
    RAIZ,
    levantar_backend,
    percentil,
    token_de_carlos,
)

USUARIOS = [1, 5, 10]
PETICIONES_POR_NIVEL = 40
META_MS = 1500
BASE = f"http://127.0.0.1:{PUERTO}/api/v1/chat"
# Nuevas: el número cambia en cada una, así nunca coinciden con la caché (firma distinta).
NUEVAS = [
    "¿Qué tasa paga el plazo fijo a {n} días?",
    "¿Cuánto rinde un depósito de {n} soles en un año?",
    "¿Qué comisión cobran por retirar {n} soles en un cajero de otro banco?",
    "¿Puedo pagar mi préstamo en {n} cuotas?",
]


def frecuentes() -> list[str]:
    sys.path.insert(0, str(RAIZ / "backend"))
    from app.services.ia.precalentamiento import PREGUNTAS_FRECUENTES

    return PREGUNTAS_FRECUENTES


def pregunta(i: int, nivel: int) -> tuple[str, str]:
    tipo = ["crítica", "nueva", "crítica", "repetida"][i % 4]
    if tipo == "crítica":
        return tipo, CRITICAS[i % len(CRITICAS)]
    if tipo == "nueva":
        return tipo, NUEVAS[(i // 4) % len(NUEVAS)].format(n=1000 * nivel + i + 7)
    lista = frecuentes()
    return tipo, lista[(i // 4) % len(lista)]


async def esperar_precalentamiento(minimo: int, segundos: int = 300) -> int:
    from redis.asyncio import Redis

    sys.path.insert(0, str(RAIZ / "backend"))
    from app.config import get_settings

    redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    total, quieto = 0, 0
    for _ in range(segundos):
        claves = [k async for k in redis.scan_iter("cache:informativa:*:indice")]
        nuevo = sum([await redis.zcard(k) for k in claves])
        # Con RAG no todas se cachean (las que los documentos no cubren): basta con que deje de
        # crecer durante 20 s.
        quieto = quieto + 1 if nuevo == total and nuevo > 0 else 0
        total = nuevo
        if total >= minimo or quieto >= 20:
            break
        await asyncio.sleep(1)
    await redis.aclose()
    return total


async def limpiar_cache() -> None:
    from redis.asyncio import Redis

    sys.path.insert(0, str(RAIZ / "backend"))
    from app.config import get_settings

    redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    claves = [k async for k in redis.scan_iter("cache:informativa:*")]
    if claves:
        await redis.delete(*claves)
    await redis.aclose()


async def una(api: httpx.AsyncClient, tipo: str, texto: str) -> dict:
    conversacion = (await api.post("/conversaciones")).json()["id_conversacion"]
    inicio = time.perf_counter()
    ttft, origen = None, None
    async with api.stream(
        "POST", f"/conversaciones/{conversacion}/mensajes", json={"contenido": texto}
    ) as r:
        evento = None
        async for linea in r.aiter_lines():
            if linea.startswith("event: "):
                evento = linea[7:]
                if evento == "token" and ttft is None:
                    ttft = (time.perf_counter() - inicio) * 1000
            elif linea.startswith("data: ") and evento == "done":
                origen = json.loads(linea[6:]).get("origen")
    total = (time.perf_counter() - inicio) * 1000
    return {"tipo": tipo, "ttft": ttft or total, "total": total, "origen": origen}


async def nivel(api: httpx.AsyncClient, usuarios: int) -> list[dict]:
    semaforo = asyncio.Semaphore(usuarios)

    async def limitada(i: int) -> dict:
        async with semaforo:
            return await una(api, *pregunta(i, usuarios))

    return await asyncio.gather(*(limitada(i) for i in range(PETICIONES_POR_NIVEL)))


def filas(usuarios: int, resultados: list[dict]) -> list[str]:
    por_tipo = defaultdict(list)
    for r in resultados:
        por_tipo[r["tipo"]].append(r)
    lineas = []
    for tipo in ("crítica", "repetida", "nueva"):
        grupo = por_tipo[tipo]
        origenes = Counter(r["origen"] for r in grupo)
        lineas.append(
            f"| {usuarios} | {tipo} | {len(grupo)} | {dict(origenes)} "
            f"| {percentil([r['ttft'] for r in grupo], 95):.0f} "
            f"| {percentil([r['total'] for r in grupo], 95):.0f} |"
        )
    p95 = percentil([r["ttft"] for r in resultados], 95)
    aciertos = sum(r["origen"] == "cache" for r in resultados)
    lineas.append(
        f"| **{usuarios}** | **todas** | {len(resultados)} | caché: {aciertos} "
        f"| **{p95:.0f} {'✅' if p95 <= META_MS else '❌'}** "
        f"| {percentil([r['total'] for r in resultados], 95):.0f} |"
    )
    return lineas


async def principal() -> str:
    await limpiar_cache()
    proceso = await levantar_backend(PRECALENTAR="true")
    lineas = [
        "# RNF-01: mezcla de la sección 5 con usuarios simultáneos",
        "",
        f"Fecha: {datetime.now():%Y-%m-%d %H:%M} · Laptop RTX 5060 · llama3.1:8b con "
        "OLLAMA_NUM_PARALLEL=4 · bge-m3 en CPU · backend uvicorn real · caché semántica "
        "precalentada.",
        "",
    ]
    try:
        cacheadas = await esperar_precalentamiento(len(frecuentes()))
        # El token se pide DESPUÉS: la sesión vence a los 5 min sin actividad (RNF-03).
        cabeceras = {"Authorization": f"Bearer {await token_de_carlos()}"}
        lineas += [
            f"Caché precalentada al iniciar: {cacheadas} respuestas.",
            "",
            f"Mezcla: 50 % críticas, 25 % informativas repetidas, 25 % informativas nuevas · "
            f"{PETICIONES_POR_NIVEL} peticiones por nivel · meta: p95 de ttft ≤ {META_MS} ms.",
            "",
            "| Usuarios a la vez | Tipo | n | Origen (done) | ttft p95 (ms) | total p95 (ms) |",
            "|---|---|---|---|---|---|",
        ]
        async with httpx.AsyncClient(base_url=BASE, timeout=600, headers=cabeceras) as api:
            for usuarios in USUARIOS:
                print(f"{usuarios} usuarios...", file=sys.stderr)  # noqa: T201
                lineas += filas(usuarios, await nivel(api, usuarios))
    finally:
        proceso.terminate()
        proceso.wait()
    return "\n".join(lineas) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--guardar", action="store_true")
    texto = asyncio.run(principal())
    sys.stdout.buffer.write(texto.encode("utf-8"))
    if parser.parse_args().guardar:
        nombre = f"rnf01_mezcla_carga_{datetime.now():%Y-%m-%d}.md"
        (RAIZ / "docs" / "evidencias" / nombre).write_text(texto, encoding="utf-8")
        print(f"\nGuardado en docs/evidencias/{nombre}", file=sys.stderr)  # noqa: T201


if __name__ == "__main__":
    main()
