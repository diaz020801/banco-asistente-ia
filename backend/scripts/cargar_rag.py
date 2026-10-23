"""Carga los documentos oficiales de docs_rag/ en pgvector (RAG). Idempotente.

Uso (desde backend/):  python -m scripts.cargar_rag
Usa los mismos embeddings que el backend (LLM_PROVEEDOR=ollama → bge-m3 en CPU vía Ollama).
Hay que recargar si se cambia un documento o el proveedor: lo detecta solo por la versión.
"""

import asyncio


async def main() -> None:
    from app.database import SesionLocal, motor
    from app.services.ia.embeddings import obtener_embeddings
    from app.services.ia.rag import cargar_documentos

    embeddings = obtener_embeddings()
    async with SesionLocal() as db:
        resultado = await cargar_documentos(db, embeddings)
    await motor.dispose()
    for fuente, estado in resultado.items():
        print(f"{fuente}: {estado}")  # noqa: T201
    print(f"Embeddings: {embeddings.nombre}")  # noqa: T201


if __name__ == "__main__":
    asyncio.run(main())
