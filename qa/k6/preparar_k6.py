"""Prepara una corrida de k6: espera la caché precalentada y escribe el token y las consultas.

k6 no hace el login (teclado aleatorio + TOTP): eso lo prueba RNF-03. Aquí se crea una sesión
de Carlos igual que en las mediciones con Python y se pasa a k6 en un JSON temporal (fuera del
repositorio). Las preguntas frecuentes salen del backend: una sola fuente de verdad.

Uso (desde backend/ con el entorno virtual activo; lo llama qa\\k6\\correr_k6.ps1):
    python ..\\qa\\k6\\preparar_k6.py [--esperar-cache]
"""

import argparse
import asyncio
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from medir_latencia_llm import CRITICAS, token_de_carlos  # noqa: E402
from medir_rnf01_mezcla import esperar_precalentamiento, frecuentes  # noqa: E402

# Contiene un token de sesión: siempre en la carpeta temporal del usuario (la lee correr_k6.ps1).
SALIDA = Path(tempfile.gettempdir()) / "banco_k6" / "datos.json"


async def principal(esperar_cache: bool) -> dict:
    if esperar_cache:
        cacheadas = await esperar_precalentamiento(len(frecuentes()))
        print(f"Caché precalentada: {cacheadas} respuestas", file=sys.stderr)  # noqa: T201
    # El token se pide al final: la sesión vence a los 5 min sin actividad (RNF-03).
    return {"token": await token_de_carlos(), "criticas": CRITICAS, "frecuentes": frecuentes()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--esperar-cache", action="store_true")
    argumentos = parser.parse_args()
    datos = asyncio.run(principal(argumentos.esperar_cache))
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
