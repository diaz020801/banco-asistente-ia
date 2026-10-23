"""RNF-04 con Ollama real: cambiar el modelo azul → verde con 0 conversaciones interrumpidas.

Contra un uvicorn real y Ollama en la laptop con GPU:
  1. Se abren 50 conversaciones con el azul y envían su primer mensaje A LA VEZ.
  2. A los pocos segundos, con esos mensajes todavía en curso, el administrador activa el verde
     (prueba de humo incluida).
  3. Las 50 envían un segundo mensaje (deben seguir con el azul: drenado) y se abren 10
     conversaciones nuevas (deben usar el verde).
  4. Al final se vuelve al azul (reversión) para dejar el sistema como estaba.
Criterio: todas las respuestas terminan con `done` → 0 interrumpidas.

Uso (PowerShell, desde backend/ con el entorno virtual activo; Docker con db y redis, Ollama con
llama3.1:8b y banco-verde creados):
    python ..\\qa\\medir_rnf04_bluegreen.py --guardar
"""

import argparse
import asyncio
import base64
import itertools
import os
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from medir_latencia_llm import PUERTO, RAIZ, levantar_backend, percentil, token_de_carlos  # noqa: E402

CONVERSACIONES = 50
NUEVAS = 10
SEGUNDOS_ANTES_DEL_CAMBIO = 5
# Un número distinto por mensaje: no está en la caché, lo redacta el modelo y el mensaje sigue
# en curso cuando llega el cambio (con una pregunta frecuente saldría de la caché al instante).
PREGUNTA = "¿Qué tasa paga el plazo fijo a {n} días?"
_numeros = itertools.count(int(time.time()) % 100000)
BASE = f"http://127.0.0.1:{PUERTO}/api/v1"


async def mensaje(api: httpx.AsyncClient, id_conversacion: str, fase: str) -> dict:
    inicio = time.perf_counter()
    resultado = {"fase": fase, "completo": False, "color": None, "ttft_ms": None}
    try:
        cuerpo = {"contenido": PREGUNTA.format(n=next(_numeros))}
        async with api.stream(
            "POST", f"/chat/conversaciones/{id_conversacion}/mensajes", json=cuerpo
        ) as r:
            evento = None
            async for linea in r.aiter_lines():
                if linea.startswith("event: "):
                    evento = linea[7:]
                elif linea.startswith("data: ") and evento == "meta":
                    resultado["color"] = _color(linea[6:])
                if evento == "token" and resultado["ttft_ms"] is None:
                    resultado["ttft_ms"] = (time.perf_counter() - inicio) * 1000
                if evento == "done":
                    resultado["completo"] = r.status_code == 200
    except httpx.HTTPError as error:
        resultado["error"] = repr(error)
    resultado["total_ms"] = (time.perf_counter() - inicio) * 1000
    return resultado


def _color(datos: str) -> str | None:
    import json

    return json.loads(datos).get("modelo", {}).get("color")


async def conversacion_nueva(api: httpx.AsyncClient) -> str:
    return (await api.post("/chat/conversaciones")).json()["id_conversacion"]


async def activar(api: httpx.AsyncClient, color: str, clave: str) -> tuple[int, float]:
    modelos = (await api.get("/admin/modelos", headers={"X-Admin-Key": clave})).json()
    destino = next(m for m in modelos if m["color"] == color)
    inicio = time.perf_counter()
    respuesta = await api.post(
        f"/admin/modelos/{destino['id_modelo']}/activar", headers={"X-Admin-Key": clave}
    )
    return respuesta.status_code, (time.perf_counter() - inicio) * 1000


async def cambio_a_mitad(api, clave) -> tuple[int, float]:
    await asyncio.sleep(SEGUNDOS_ANTES_DEL_CAMBIO)
    return await activar(api, "verde", clave)


async def escenario(api: httpx.AsyncClient, clave: str) -> tuple[list[dict], tuple]:
    estado, _ = await activar(api, "azul", clave)  # partir del azul
    if estado != 200:
        raise SystemExit(f"No se pudo dejar el azul activo al empezar (HTTP {estado})")
    abiertas = [await conversacion_nueva(api) for _ in range(CONVERSACIONES)]
    *primera, cambio = await asyncio.gather(
        *(mensaje(api, c, "1. en curso durante el cambio") for c in abiertas),
        cambio_a_mitad(api, clave),
    )
    nuevas = [await conversacion_nueva(api) for _ in range(NUEVAS)]
    despues = await asyncio.gather(
        *(mensaje(api, c, "2. en curso, después del cambio") for c in abiertas),
        *(mensaje(api, c, "3. nuevas, después del cambio") for c in nuevas),
    )
    await activar(api, "azul", clave)  # reversión: dejar todo como estaba
    return [*primera, *despues], cambio


def reporte(resultados: list[dict], cambio: tuple, abiertas: int) -> str:
    interrumpidas_msgs = [r for r in resultados if not r["completo"]]
    lineas = [
        "# RNF-04: cambio Blue-Green con Ollama real",
        "",
        f"Fecha: {datetime.now():%Y-%m-%d %H:%M} · Laptop RTX 5060 · azul = llama3.1:8b, "
        "verde = banco-verde (mismo modelo base, otro Modelfile) · backend uvicorn real.",
        "",
        f"**Mensajes interrumpidos: {len(interrumpidas_msgs)} de {len(resultados)} → "
        f"{'✅ 0 conversaciones interrumpidas' if not interrumpidas_msgs else '❌ hubo cortes'}**",
        "",
        f"Activación del verde (con prueba de humo), lanzada {SEGUNDOS_ANTES_DEL_CAMBIO} s después "
        f"de que {abiertas} conversaciones enviaran su mensaje: HTTP {cambio[0]} en "
        f"{cambio[1]:.0f} ms.",
        "",
        "| Fase | Mensajes | Completos (`done`) | Respondió azul | Respondió verde "
        "| ttft p95 (ms) | total p95 (ms) |",
        "|---|---|---|---|---|---|---|",
    ]
    for fase in sorted({r["fase"] for r in resultados}):
        grupo = [r for r in resultados if r["fase"] == fase]
        colores = Counter(r["color"] for r in grupo)
        ttft = [r["ttft_ms"] for r in grupo if r["ttft_ms"] is not None] or [0]
        lineas.append(
            f"| {fase} | {len(grupo)} | {sum(r['completo'] for r in grupo)} | {colores['azul']} "
            f"| {colores['verde']} | {percentil(ttft, 95):.0f} "
            f"| {percentil([r['total_ms'] for r in grupo], 95):.0f} |"
        )
    lineas += [
        "",
        "Esperado: las fases 1 y 2 las responde el azul (las conversaciones terminan con el modelo "
        "con que empezaron) y la fase 3 el verde.",
        "",
        "Nota: cada mensaje lleva una pregunta distinta (no sale de la caché: lo redacta el "
        f"modelo). Ollama atiende 4 a la vez (`OLLAMA_NUM_PARALLEL=4`), así que con {abiertas} "
        "mensajes simultáneos los tiempos incluyen la cola, y la prueba de humo del verde también "
        "espera en ella. Esta prueba mide continuidad (RNF-04), no latencia (RNF-01).",
    ]
    return "\n".join(lineas) + "\n"


async def principal() -> str:
    clave = base64.b64encode(os.urandom(32)).decode()
    cabeceras = {"Authorization": f"Bearer {await token_de_carlos()}"}
    proceso = await levantar_backend(ADMIN_CLAVE_B64=clave)
    try:
        async with httpx.AsyncClient(base_url=BASE, timeout=600, headers=cabeceras) as api:
            resultados, cambio = await escenario(api, clave)
    finally:
        proceso.terminate()
        proceso.wait()
    return reporte(resultados, cambio, CONVERSACIONES)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--guardar", action="store_true")
    texto = asyncio.run(principal())
    sys.stdout.buffer.write(texto.encode("utf-8"))
    if parser.parse_args().guardar:
        destino = (
            RAIZ / "docs" / "evidencias" / f"rnf04_bluegreen_ollama_{datetime.now():%Y-%m-%d}.md"
        )
        destino.write_text(texto, encoding="utf-8")
        print(f"\nGuardado en {destino}", file=sys.stderr)  # noqa: T201


if __name__ == "__main__":
    main()
