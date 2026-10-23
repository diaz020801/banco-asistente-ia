"""Calibra la distancia máxima del RAG con bge-m3 real (RNF-05).

Carga los documentos de docs_rag/ y mide la distancia coseno del fragmento más cercano para
preguntas que SÍ tienen respuesta en los documentos y otras que NO. El umbral (RAG_DISTANCIA_MAXIMA)
debe separar ambos grupos: por encima, el asistente dice que no tiene la información.

Uso (desde backend/ con el entorno virtual activo, Ollama con bge-m3):
    python ..\\qa\\calibrar_rag.py --guardar
"""

import argparse
import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path

os.environ["LLM_PROVEEDOR"] = "ollama"
RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))

from app.config import get_settings  # noqa: E402
from app.database import SesionLocal, motor  # noqa: E402
from app.services.ia.embeddings import obtener_embeddings  # noqa: E402
from app.services.ia.rag import buscar, cargar_documentos  # noqa: E402

CON_RESPUESTA = [
    ("¿Qué tasa paga el plazo fijo a 360 días?", "plazo fijo"),
    ("¿cobran mantenimiento en la cuenta de ahorros?", "Cuentas de ahorro"),
    ("¿cuánto cuesta una transferencia interbancaria inmediata?", "transferencias"),
    ("requisitos para un préstamo personal", "préstamo personal"),
    ("¿atienden los sábados?", "Horario"),
    ("¿qué hago si olvidé mi clave?", "Olvidé mi clave"),
    ("¿cómo activo el token digital?", "Token digital"),
    ("¿qué beneficios tiene la cuenta sueldo?", "Cuenta Sueldo"),
    ("¿puedo retirar mi CTS?", "CTS"),
    ("¿cuánto cobran por retirar en un cajero de otro banco?", "retiros"),
    ("¿qué pasa si cancelo mi plazo fijo antes?", "plazo fijo"),
    ("¿cuál es el límite diario para transferir por la app?", "Límites"),
]
SIN_RESPUESTA = [
    "¿tienen seguro vehicular?",
    "¿puedo invertir en acciones de la bolsa con ustedes?",
    "¿cuál es la tasa de la tarjeta de crédito Platinum?",
    "¿tienen agencias en Cusco?",
    "¿aceptan pagos con criptomonedas?",
    "¿cuánto cobra Western Union por remesas?",
]


async def principal() -> str:
    ajustes = get_settings()
    umbral = ajustes.rag_distancia_maxima
    ajustes.rag_distancia_maxima = 2.0  # para ver todas las distancias
    emb = obtener_embeddings()
    lineas = [
        "# RAG: calibración de la distancia máxima (bge-m3)",
        "",
        f"Fecha: {datetime.now():%Y-%m-%d %H:%M} · umbral configurado: {umbral}",
        "",
        "| Grupo | Distancia | ¿Pasa el umbral? | ¿Fragmento correcto? | Pregunta |",
        "|---|---|---|---|---|",
    ]
    async with SesionLocal() as db:
        await cargar_documentos(db, emb)
        for pregunta, esperado in CON_RESPUESTA:
            f = (await buscar(db, await emb.embeber(pregunta), k=1))[0]
            correcto = "✅" if esperado.lower() in f.contenido.lower() else "❌"
            pasa = "✅" if f.distancia <= umbral else "❌"
            lineas.append(
                f"| con respuesta | {f.distancia:.3f} | {pasa} | {correcto} | {pregunta} |"
            )
        for pregunta in SIN_RESPUESTA:
            f = (await buscar(db, await emb.embeber(pregunta), k=1))[0]
            pasa = "❌ (pasa: lo filtra el prompt)" if f.distancia <= umbral else "✅ no pasa"
            lineas.append(f"| sin respuesta | {f.distancia:.3f} | {pasa} | — | {pregunta} |")
    await motor.dispose()
    return "\n".join(lineas) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--guardar", action="store_true")
    texto = asyncio.run(principal())
    sys.stdout.buffer.write(texto.encode("utf-8"))
    if parser.parse_args().guardar:
        nombre = f"rnf05_rag_calibracion_{datetime.now():%Y-%m-%d}.md"
        (RAIZ / "docs" / "evidencias" / nombre).write_text(texto, encoding="utf-8")


if __name__ == "__main__":
    main()
