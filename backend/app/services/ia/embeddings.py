"""Embeddings para la caché semántica (y el RAG de la capa 6).

- `EmbeddingsOllama`: bge-m3 (multilingüe, 1 024 dimensiones) vía Ollama, EN CPU (num_gpu 0):
  en la GPU no cabe junto con llama3.1:8b y NUM_PARALLEL=4, y lo sacaría de memoria. Medido el
  23/10/2026: ~50 ms por pregunta.
- `EmbeddingsFalso`: determinista y sin red, para pytest (bolsa de palabras con hashing): textos
  con las mismas palabras quedan cerca.
"""

import hashlib
import math
from functools import lru_cache
from typing import Protocol

import httpx

from app.config import get_settings
from app.services.ia.clasificador import normalizar


class EmbeddingsNoDisponiblesError(Exception):
    """Ollama no respondió: la caché se omite y se sigue sin ella."""


class ModeloEmbeddings(Protocol):
    nombre: str  # entra en la versión del RAG: vectores de modelos distintos no se comparan

    async def embeber(self, texto: str) -> list[float]: ...


def _normalizar_vector(vector: list[float]) -> list[float]:
    norma = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / norma for v in vector]


class EmbeddingsFalso:
    DIMENSION = 1024  # la misma columna vector(1024) del RAG que bge-m3
    nombre = "falso-bolsa-de-palabras"

    def __init__(self) -> None:
        self.textos: list[str] = []

    async def embeber(self, texto: str) -> list[float]:
        self.textos.append(texto)
        vector = [0.0] * self.DIMENSION
        for palabra in normalizar(texto).split():
            indice = int(hashlib.sha256(palabra.encode()).hexdigest(), 16) % self.DIMENSION
            vector[indice] += 1.0
        return _normalizar_vector(vector)


class EmbeddingsOllama:
    def __init__(
        self,
        url: str,
        modelo: str = "bge-m3",
        en_cpu: bool = True,
        transporte: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.modelo = modelo
        self.nombre = modelo
        self.opciones = {"num_gpu": 0} if en_cpu else {}
        self._http = httpx.AsyncClient(
            base_url=url, timeout=httpx.Timeout(10, connect=3), transport=transporte
        )

    async def embeber(self, texto: str) -> list[float]:
        cuerpo = {
            "model": self.modelo,
            "input": texto,
            "keep_alive": "30m",
            "options": self.opciones,
        }
        try:
            respuesta = await self._http.post("/api/embed", json=cuerpo)
            respuesta.raise_for_status()
            return respuesta.json()["embeddings"][0]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as error:
            raise EmbeddingsNoDisponiblesError(str(error)) from error


@lru_cache
def obtener_embeddings() -> ModeloEmbeddings:
    """Dependencia de FastAPI. Las pruebas la reemplazan con app.dependency_overrides."""
    ajustes = get_settings()
    if ajustes.llm_proveedor == "ollama":
        return EmbeddingsOllama(ajustes.ollama_url, ajustes.embeddings_modelo)
    return EmbeddingsFalso()
