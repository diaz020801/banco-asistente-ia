"""RNF-01, puerta de latencia (cronograma: 25/10): ¿el primer fragmento llega en ≤ 1,5 s (p95)?

Definición acordada (22/10/2026): RNF-01 se mide hasta el PRIMER FRAGMENTO visible (ttft) y se
reporta aparte el tiempo total por tipo de respuesta.

Mide en esta laptop (RTX 5060), con Ollama corriendo y los modelos descargados:
  A. LLM directo: arranque en frío, ttft y total de preguntas informativas, y clasificación JSON.
  B. Punta a punta por HTTP contra un uvicorn real: mezcla de consultas críticas (plantilla) e
     informativas (modelo), midiendo hasta el primer evento `token` del SSE.

Medición PRELIMINAR para decidir el modelo. La oficial es con k6 contra el backend levantado (F-11).

Uso (PowerShell, desde backend/ con el entorno virtual activo, Docker con db y redis arriba,
`alembic upgrade head` y la semilla cargada):
    python ..\\qa\\medir_latencia_llm.py --modelos llama3.1:8b llama3.2:3b --n 50 --guardar
"""

import argparse
import asyncio
import math
import os
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))

META_TTFT_MS = 1500
OLLAMA = "http://localhost:11434"

INFORMATIVAS = [
    "¿Qué tasa paga el plazo fijo a 360 días?",
    "¿Cuánto cobran por mantenimiento de la cuenta de ahorros?",
    "¿Qué requisitos piden para abrir una cuenta en dólares?",
    "¿Cuál es el horario de atención de las agencias?",
    "¿Qué es la TREA de una cuenta de ahorros?",
    "¿Cuánto cuesta la tarjeta de débito?",
    "¿Qué comisión cobran por una transferencia interbancaria?",
    "¿Puedo depositar mi CTS en el banco?",
    "¿Qué beneficios tiene la cuenta sueldo?",
    "¿Cómo solicito un préstamo personal?",
]
CRITICAS = [
    "¿Cuánta plata tengo?",
    "mis últimos movimientos",
    "bloquea mi tarjeta",
    "saldo de mi cuenta en dólares",
    "¿en qué gasté esta semana?",
]
AMBIGUAS = [
    "tengo un problema con mi cuenta",
    "necesito ayuda con algo del banco",
    "me llegó un mensaje raro del banco",
    "quiero hacer un reclamo",
    "no me funciona la app",
]


@dataclass(frozen=True)
class Medicion:
    tipo: str
    ttft_ms: float
    total_ms: float


def percentil(valores: list[float], p: float) -> float:
    """Percentil por rango más cercano (el que usa k6)."""
    ordenados = sorted(valores)
    return ordenados[max(0, math.ceil(p / 100 * len(ordenados)) - 1)]


def resumen(valores: list[float]) -> str:
    return f"{statistics.median(valores):.0f} | {percentil(valores, 95):.0f} | {max(valores):.0f}"


# ---------------------------------------------------------------- A. LLM directo


async def descargar_de_gpu(http: httpx.AsyncClient, modelo: str) -> None:
    await http.post("/api/generate", json={"model": modelo, "keep_alive": 0})
    await asyncio.sleep(2)


async def medir_generacion(llm, pregunta: str) -> Medicion:
    from app.services.ia.orquestador import SISTEMA_PRODUCTOS

    inicio = time.perf_counter()
    ttft = None
    async for _ in llm.generar(SISTEMA_PRODUCTOS, pregunta):
        ttft = ttft or (time.perf_counter() - inicio) * 1000
    return Medicion("informativa", ttft or 0, (time.perf_counter() - inicio) * 1000)


async def medir_directo(modelo: str, n: int) -> dict:
    from app.services.ia.llm import ClienteOllama

    llm = ClienteOllama(OLLAMA, modelo)
    async with httpx.AsyncClient(base_url=OLLAMA, timeout=120) as http:
        await descargar_de_gpu(http, modelo)
        frio = await medir_generacion(llm, INFORMATIVAS[0])
        calientes = [
            await medir_generacion(llm, INFORMATIVAS[i % len(INFORMATIVAS)]) for i in range(n)
        ]
        clasificaciones = []
        for texto in AMBIGUAS * 4:
            inicio = time.perf_counter()
            await llm.clasificar(texto)
            clasificaciones.append((time.perf_counter() - inicio) * 1000)
        vram = (await http.get("/api/ps")).json()
    return {"frio": frio, "calientes": calientes, "clasificar": clasificaciones, "ps": vram}


# ---------------------------------------------------------------- B. punta a punta


PUERTO = 8077


async def token_de_carlos() -> str:
    from sqlalchemy import select

    from app.database import SesionLocal, motor
    from app.models import Cliente
    from app.redis_cliente import get_redis
    from app.services.sesiones import crear_sesion

    async with SesionLocal() as db:
        id_carlos = await db.scalar(select(Cliente.id_cliente).where(Cliente.nombres == "Carlos"))
        token = (await crear_sesion(db, get_redis(), id_carlos, "totp")).token
    await motor.dispose()
    return token


async def nombre_modelo_activo() -> str:
    from app.database import SesionLocal, motor
    from app.services.ia.modelos import modelo_activo

    async with SesionLocal() as db:
        nombre = (await modelo_activo(db)).nombre
    await motor.dispose()
    return nombre


def terminar(proceso: subprocess.Popen) -> None:
    proceso.terminate()
    proceso.wait()


async def detener(proceso: subprocess.Popen) -> None:
    """Termina el proceso y espera a que salga, sin bloquear el event loop."""
    await asyncio.to_thread(terminar, proceso)


async def levantar_backend(**entorno_extra: str) -> subprocess.Popen:
    """uvicorn REAL: el ASGITransport de httpx junta toda la respuesta y ocultaría el streaming."""
    entorno = os.environ | {"LLM_PROVEEDOR": "ollama"} | entorno_extra
    # En otro hilo para no bloquear el event loop. Comando fijo, sin entrada externa.
    proceso = await asyncio.to_thread(
        subprocess.Popen,
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PUERTO), "--log-level",
         "warning"],
        cwd=RAIZ / "backend", env=entorno,
    )  # fmt: skip
    async with httpx.AsyncClient() as http:
        for _ in range(60):
            try:
                if (await http.get(f"http://127.0.0.1:{PUERTO}/health")).status_code == 200:
                    return proceso
            except httpx.TransportError:
                await asyncio.sleep(0.5)
    await detener(proceso)
    raise SystemExit("El backend no levantó")


async def medir_api(modelo: str, n: int) -> list[Medicion]:
    """Por HTTP contra el backend levantado. Mezcla: 50 % críticas, 50 % informativas.

    El backend usa el modelo ACTIVO de la tabla modelo_ia: solo se mide ese."""
    if await nombre_modelo_activo() != modelo:
        return []
    cabeceras = {"Authorization": f"Bearer {await token_de_carlos()}"}
    proceso = await levantar_backend()
    mediciones = []
    try:
        base = f"http://127.0.0.1:{PUERTO}/api/v1/chat"
        async with httpx.AsyncClient(base_url=base, timeout=60, headers=cabeceras) as api:
            for i in range(n):
                critica = i % 2 == 0
                lista = CRITICAS if critica else INFORMATIVAS
                conversacion = (await api.post("/conversaciones")).json()["id_conversacion"]
                ruta = f"/conversaciones/{conversacion}/mensajes"
                mediciones.append(await medir_sse(api, ruta, lista[i % len(lista)], critica))
    finally:
        await detener(proceso)
    return mediciones


async def medir_sse(api, ruta, texto, critica) -> Medicion:
    inicio = time.perf_counter()
    ttft = None
    async with api.stream("POST", ruta, json={"contenido": texto}) as r:
        async for linea in r.aiter_lines():
            if linea.startswith("event: token") and ttft is None:
                ttft = (time.perf_counter() - inicio) * 1000
    total = (time.perf_counter() - inicio) * 1000
    return Medicion(
        "crítica (plantilla)" if critica else "informativa (modelo)", ttft or total, total
    )


# ---------------------------------------------------------------- reporte


def veredicto(api: list[Medicion]) -> str:
    if not api:
        return (
            "*Punta a punta (B) no medido: el backend usa el modelo activo de `modelo_ia`, y este "
            "no lo es.*"
        )
    p95 = percentil([m.ttft_ms for m in api], 95)
    cumple = "✅ cumple" if p95 <= META_TTFT_MS else "❌ no cumple"
    return f"**RNF-01 (punta a punta): p95 de ttft = {p95:.0f} ms → {cumple}** (meta ≤ 1500 ms)"


def seccion_modelo(modelo: str, directo: dict, api: list[Medicion]) -> list[str]:
    calientes = directo["calientes"]
    ttft_api = [m.ttft_ms for m in api]
    vram = next((m for m in directo["ps"].get("models", []) if m["name"].startswith(modelo)), {})
    lineas = [
        f"## {modelo}",
        "",
        veredicto(api),
        "",
        "| Medición | n | p50 (ms) | p95 (ms) | máx (ms) |",
        "|---|---|---|---|---|",
        f"| A. Arranque en frío: ttft | 1 | {directo['frio'].ttft_ms:.0f} | — | — |",
        f"| A. Informativa (modelo caliente): ttft | {len(calientes)} | "
        f"{resumen([m.ttft_ms for m in calientes])} |",
        f"| A. Informativa: tiempo total | {len(calientes)} | "
        f"{resumen([m.total_ms for m in calientes])} |",
        f"| A. Clasificación JSON (respaldo de las reglas) | {len(directo['clasificar'])} | "
        f"{resumen(directo['clasificar'])} |",
    ]
    for tipo in sorted({m.tipo for m in api}):
        grupo = [m for m in api if m.tipo == tipo]
        lineas.append(
            f"| B. API, {tipo}: ttft | {len(grupo)} | {resumen([m.ttft_ms for m in grupo])} |"
        )
        lineas.append(
            f"| B. API, {tipo}: total | {len(grupo)} | {resumen([m.total_ms for m in grupo])} |"
        )
    if api:
        lineas.append(f"| **B. API, todas: ttft** | {len(api)} | {resumen(ttft_api)} |")
    if vram:
        lineas += ["", f"VRAM usada por el modelo: {vram.get('size_vram', 0) / 2**30:.1f} GiB."]
    return [*lineas, ""]


def reporte(resultados: dict) -> str:
    lineas = [
        "# RNF-01: puerta de latencia con Ollama (medición preliminar)",
        "",
        f"Fecha: {datetime.now():%Y-%m-%d %H:%M} · Equipo: laptop con NVIDIA RTX 5060 (8 GB) · "
        "Ollama local, modelo residente (keep_alive), respuestas de hasta 150 tokens.",
        "",
        "Definición acordada: **ttft = tiempo hasta el primer fragmento visible**; "
        "meta p95 ≤ 1 500 ms. Las consultas críticas se responden con plantilla (sin modelo). "
        "Peticiones de una en una (sin concurrencia): la carga con varios usuarios la mide k6 "
        "(F-11). Aún sin caché semántica (capa 6).",
        "",
    ]
    for modelo, (directo, api) in resultados.items():
        lineas += seccion_modelo(modelo, directo, api)
    return "\n".join(lineas)


async def principal(modelos: list[str], n: int) -> dict:
    resultados = {}
    for modelo in modelos:
        print(f"Midiendo {modelo}...", file=sys.stderr)  # noqa: T201
        directo = await medir_directo(modelo, n)
        resultados[modelo] = (directo, await medir_api(modelo, n))
    return resultados


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--modelos", nargs="+", default=["llama3.1:8b"])
    parser.add_argument("--n", type=int, default=50)
    parser.add_argument("--guardar", action="store_true")
    argumentos = parser.parse_args()

    texto = reporte(asyncio.run(principal(argumentos.modelos, argumentos.n)))
    sys.stdout.buffer.write(texto.encode("utf-8"))
    if argumentos.guardar:
        destino = (
            RAIZ / "docs" / "evidencias" / f"rnf01_latencia_ollama_{datetime.now():%Y-%m-%d}.md"
        )
        destino.write_text(texto, encoding="utf-8")
        print(f"\nGuardado en {destino}", file=sys.stderr)  # noqa: T201


if __name__ == "__main__":
    main()
