"""RNF-01 con carga: ¿cuántos usuarios simultáneos aguanta Ollama con ttft p95 ≤ 1,5 s?

Ollama atiende por defecto una petición a la vez (OLLAMA_NUM_PARALLEL=1): con 50 mensajes
simultáneos el p95 del primer fragmento llegó a ~61 s (evidencia de RNF-04). Este script reinicia
Ollama con distintos OLLAMA_NUM_PARALLEL y lanza N preguntas informativas a la vez.

ADVERTENCIA: detiene y reinicia el servidor de Ollama de esta máquina. Al terminar lo deja con su
configuración por defecto.

Uso (PowerShell, desde backend/ con el entorno virtual activo):
    python ..\\qa\\medir_concurrencia_ollama.py --guardar
"""

import argparse
import asyncio
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from medir_latencia_llm import INFORMATIVAS, RAIZ, detener, percentil  # noqa: E402

OLLAMA = "http://localhost:11434"
MODELO = "llama3.1:8b"
PARALELOS = [1, 2, 4]
USUARIOS = [1, 5, 10, 20]
META_MS = 1500


def ejecutable() -> str:
    return shutil.which("ollama") or str(Path.home() / "AppData/Local/Programs/Ollama/ollama.exe")


def detener_ollama() -> None:
    taskkill = shutil.which("taskkill") or "taskkill"
    for nombre in ("ollama.exe", "ollama app.exe"):
        subprocess.run([taskkill, "/IM", nombre, "/F"], capture_output=True, check=False)  # noqa: S603
    time.sleep(2)


def variable_de_usuario(nombre: str) -> str | None:
    """Valor guardado con `setx` (HKCU\\Environment): la terminal actual no lo ve."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as clave:
            return str(winreg.QueryValueEx(clave, nombre)[0])
    except (ImportError, OSError):
        return None


async def iniciar_ollama(paralelo: int | None, contexto: int | None = None) -> subprocess.Popen:
    """Sin argumentos: la configuración del usuario de Windows (setx), o la de fábrica."""
    entorno = dict(os.environ)
    for nombre in ("OLLAMA_NUM_PARALLEL", "OLLAMA_CONTEXT_LENGTH"):
        if (valor := variable_de_usuario(nombre)) is not None:
            entorno[nombre] = valor
    if paralelo is not None:
        entorno["OLLAMA_NUM_PARALLEL"] = str(paralelo)
    if contexto is not None:
        entorno["OLLAMA_CONTEXT_LENGTH"] = str(contexto)
    # En otro hilo para no bloquear el event loop. Comando fijo.
    proceso = await asyncio.to_thread(
        subprocess.Popen,
        [ejecutable(), "serve"], env=entorno,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )  # fmt: skip
    async with httpx.AsyncClient() as http:
        for _ in range(60):
            try:
                if (await http.get(f"{OLLAMA}/api/version")).status_code == 200:
                    return proceso
            except httpx.TransportError:
                await asyncio.sleep(0.5)
    raise SystemExit("Ollama no levantó")


async def una_pregunta(http: httpx.AsyncClient, pregunta: str) -> tuple[float, float]:
    cuerpo = {
        "model": MODELO,
        "messages": [{"role": "user", "content": pregunta}],
        "keep_alive": "30m",
        "options": {"num_predict": 150},
    }
    inicio = time.perf_counter()
    ttft = None
    async with http.stream("POST", "/api/chat", json=cuerpo) as respuesta:
        async for _ in respuesta.aiter_lines():
            ttft = ttft or (time.perf_counter() - inicio) * 1000
    return ttft or 0.0, (time.perf_counter() - inicio) * 1000


async def medir(paralelo: int, contexto: int | None) -> list[str]:
    filas = []
    async with httpx.AsyncClient(base_url=OLLAMA, timeout=600) as http:
        await una_pregunta(http, "hola")  # carga el modelo (arranque en frío fuera de la medición)
        cargados = (await http.get("/api/ps")).json()["models"]
        vram = sum(m.get("size_vram", 0) for m in cargados)
        en_cpu = sum(m["size"] - m.get("size_vram", 0) for m in cargados)
        for usuarios in USUARIOS:
            resultados = await asyncio.gather(
                *(una_pregunta(http, INFORMATIVAS[i % len(INFORMATIVAS)]) for i in range(usuarios))
            )
            ttft = percentil([r[0] for r in resultados], 95)
            total = percentil([r[1] for r in resultados], 95)
            cumple = "✅" if ttft <= META_MS else "❌"
            filas.append(
                f"| {paralelo} | {contexto or 'por defecto'} | {vram / 2**30:.1f} GiB "
                f"(+{en_cpu / 2**30:.1f} en CPU) | {usuarios} | {ttft:.0f} {cumple} "
                f"| {total:.0f} |"
            )
            print(filas[-1], file=sys.stderr)  # noqa: T201
    return filas


async def principal(paralelos: list[int], contexto: int | None) -> str:
    lineas = [
        "# RNF-01 con carga: usuarios simultáneos en Ollama",
        "",
        f"Fecha: {datetime.now():%Y-%m-%d %H:%M} · Laptop RTX 5060 (8 GB) · {MODELO} · "
        "preguntas informativas de hasta 150 tokens, todas a la vez · Ollama directo (sin "
        "backend ni caché).",
        "",
        "| OLLAMA_NUM_PARALLEL | OLLAMA_CONTEXT_LENGTH | VRAM | Usuarios a la vez "
        "| ttft p95 (ms) | total p95 (ms) |",
        "|---|---|---|---|---|---|",
    ]
    try:
        for paralelo in paralelos:
            detener_ollama()
            proceso = await iniciar_ollama(paralelo, contexto)
            lineas += await medir(paralelo, contexto)
            await detener(proceso)
    finally:
        detener_ollama()
        await iniciar_ollama(None)  # dejarlo con la configuración del usuario
    return "\n".join(lineas) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--guardar", action="store_true")
    parser.add_argument("--paralelos", type=int, nargs="+", default=PARALELOS)
    parser.add_argument("--contexto", type=int, default=None, help="OLLAMA_CONTEXT_LENGTH")
    parser.add_argument("--sufijo", default="", help="se agrega al nombre del archivo")
    argumentos = parser.parse_args()
    texto = asyncio.run(principal(argumentos.paralelos, argumentos.contexto))
    sys.stdout.buffer.write(texto.encode("utf-8"))
    if argumentos.guardar:
        nombre = f"rnf01_concurrencia_ollama{argumentos.sufijo}_{datetime.now():%Y-%m-%d}.md"
        (RAIZ / "docs" / "evidencias" / nombre).write_text(texto, encoding="utf-8")
        print(f"\nGuardado en docs/evidencias/{nombre}", file=sys.stderr)  # noqa: T201


if __name__ == "__main__":
    main()
