"""RNF-04, puerta de VRAM (cronograma: 26/10): ¿caben el modelo azul y el verde a la vez en 8 GB?

Durante un cambio Blue-Green las conversaciones viejas terminan con el azul mientras las nuevas
usan el verde: los dos tienen que responder sin recargarse (una recarga cuesta 5-7 s y rompería
RNF-01). Escenarios:
  1. Solo azul (referencia).
  2. Azul + verde = mismo modelo base con otro Modelfile (prompt de sistema y parámetros).
  3. Azul 8b + verde 3b.
Para cada uno: VRAM (nvidia-smi y /api/ps) y ttft alternando peticiones entre ambos modelos.

Uso (PowerShell, Ollama corriendo, desde backend/ con el entorno virtual activo):
    python ..\\qa\\medir_vram_bluegreen.py --guardar
"""

import argparse
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
OLLAMA = "http://localhost:11434"
VERDE_MISMA_BASE = "banco-verde"
VERDE_3B = "banco-verde-3b"
# Solo cambia lo que se aplica por petición (prompt de sistema y temperatura). Si cambiara algo del
# proceso (num_ctx, adaptadores), Ollama recargaría el mismo archivo de pesos con la otra
# configuración: lo comprobamos el 23/10 con num_ctx 2048 (ver la evidencia).
MODELFILE_VERDE = """FROM {base}
PARAMETER temperature 0.2
SYSTEM Eres el asistente del Banco Amazónico, versión verde. Responde breve y en español.
"""
VARIANTES = {VERDE_MISMA_BASE: "llama3.1:8b", VERDE_3B: "llama3.2:3b"}
ESCENARIOS = [
    ("1. Solo azul", ["llama3.1:8b"]),
    ("2. Azul + verde (mismo modelo base, otro Modelfile)", ["llama3.1:8b", VERDE_MISMA_BASE]),
    ("3. Azul 8b + verde 3b", ["llama3.1:8b", "llama3.2:3b"]),
    ("4. Azul 3b + verde 3b (otro Modelfile)", ["llama3.2:3b", VERDE_3B]),
]
PREGUNTA = "¿Qué requisitos piden para abrir una cuenta de ahorros?"


def ejecutable_ollama() -> str:
    return shutil.which("ollama") or str(Path.home() / "AppData/Local/Programs/Ollama/ollama.exe")


def crear_verdes() -> None:
    for nombre, base in VARIANTES.items():
        with tempfile.NamedTemporaryFile(
            "w", suffix=".Modelfile", delete=False, encoding="utf-8"
        ) as f:
            f.write(MODELFILE_VERDE.format(base=base))
        subprocess.run(  # noqa: S603 - comando fijo
            [ejecutable_ollama(), "create", nombre, "-f", f.name],
            check=True, capture_output=True,
        )  # fmt: skip


def vram_nvidia_mib() -> int:
    nvidia_smi = shutil.which("nvidia-smi") or "nvidia-smi"
    salida = subprocess.run(  # noqa: S603 - comando fijo
        [nvidia_smi, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        check=True, capture_output=True, text=True,
    )  # fmt: skip
    return int(salida.stdout.strip().splitlines()[0])


async def descargar_todo(http: httpx.AsyncClient) -> None:
    for modelo in (await http.get("/api/ps")).json().get("models", []):
        await http.post("/api/generate", json={"model": modelo["name"], "keep_alive": 0})
    await asyncio.sleep(3)


async def ttft(http: httpx.AsyncClient, modelo: str) -> float:
    cuerpo = {
        "model": modelo,
        "messages": [{"role": "user", "content": PREGUNTA}],
        "keep_alive": "30m",
        "options": {"num_predict": 20},
    }
    inicio = time.perf_counter()
    async with http.stream("POST", "/api/chat", json=cuerpo) as respuesta:
        async for _ in respuesta.aiter_lines():
            return (time.perf_counter() - inicio) * 1000
    return 0.0


async def escenario(http: httpx.AsyncClient, modelos: list[str]) -> dict:
    await descargar_todo(http)
    base = vram_nvidia_mib()
    for modelo in modelos:  # carga inicial (arranque en frío, no se cuenta)
        await ttft(http, modelo)
    cargados = (await http.get("/api/ps")).json().get("models", [])
    vram = vram_nvidia_mib() - base
    # Alternar como en un cambio Blue-Green: viejas con un modelo, nuevas con el otro.
    tiempos = {m: [] for m in modelos}
    for i in range(10):
        modelo = modelos[i % len(modelos)]
        tiempos[modelo].append(await ttft(http, modelo))
    return {"cargados": cargados, "vram_mib": vram, "tiempos": tiempos}


def fila(nombre: str, r: dict) -> list[str]:
    en_gpu = ", ".join(
        f"{m['name']} ({m.get('size_vram', 0) / 2**30:.1f} GiB)" for m in r["cargados"]
    )
    ttfts = "; ".join(f"{modelo}: máx {max(t):.0f} ms" for modelo, t in r["tiempos"].items())
    recarga = any(max(t) > 1500 for t in r["tiempos"].values())
    veredicto = "❌ se recargan (no conviven)" if recarga else "✅ conviven sin recargarse"
    return [f"| {nombre} | {r['vram_mib'] / 1024:.1f} GiB | {en_gpu} | {ttfts} | {veredicto} |"]


async def principal() -> str:
    crear_verdes()
    lineas = [
        "# RNF-04: puerta de VRAM del Blue-Green",
        "",
        f"Fecha: {datetime.now():%Y-%m-%d %H:%M} · GPU: NVIDIA RTX 5060 Laptop (8 GB) · "
        "Ollama con valores por defecto.",
        "",
        "Criterio: durante el cambio los dos modelos atienden a la vez; si alguno tiene que "
        "recargarse (ttft > 1 500 ms tras la carga inicial), el Blue-Green rompería RNF-01.",
        "",
        "| Escenario | VRAM usada | Modelos en GPU (/api/ps) | ttft alternando (10 peticiones) "
        "| Resultado |",
        "|---|---|---|---|---|",
    ]
    async with httpx.AsyncClient(base_url=OLLAMA, timeout=180) as http:
        for nombre, modelos in ESCENARIOS:
            print(f"{nombre}...", file=sys.stderr)  # noqa: T201
            lineas += fila(nombre, await escenario(http, modelos))
        await descargar_todo(http)
    lineas += [
        "",
        "## Notas",
        "",
        "- Ollama identifica cada proceso por el **archivo de pesos**. Dos nombres con el mismo "
        "modelo base comparten un proceso solo si el Modelfile cambia parámetros que se aplican "
        "por petición (prompt de sistema, temperatura). Si cambia algo del proceso (`num_ctx`, "
        "adaptadores), Ollama recarga el mismo archivo con la otra configuración (~4-5 s por "
        "cambio): lo comprobamos el 23/10 con `num_ctx 2048` en el verde.",
        "- Dos modelos distintos (8b + 3b, 7,3 GiB) no caben en la VRAM libre (6,4 GiB) y se "
        "expulsan entre sí, aun con `OLLAMA_MAX_LOADED_MODELS=2`.",
        "- Modelfile del verde usado en el escenario 2:",
        "",
        "```",
        MODELFILE_VERDE.format(base="llama3.1:8b").strip(),
        "```",
    ]
    return "\n".join(lineas) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--guardar", action="store_true")
    texto = asyncio.run(principal())
    sys.stdout.buffer.write(texto.encode("utf-8"))
    if parser.parse_args().guardar:
        destino = (
            RAIZ / "docs" / "evidencias" / f"rnf04_vram_bluegreen_{datetime.now():%Y-%m-%d}.md"
        )
        destino.write_text(texto, encoding="utf-8")
        print(f"\nGuardado en {destino}", file=sys.stderr)  # noqa: T201


if __name__ == "__main__":
    main()
