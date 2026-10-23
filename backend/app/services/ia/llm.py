"""Interfaz del modelo de lenguaje y sus dos implementaciones.

- `LLMFalso`: determinista, para pytest y el CI (los tests NUNCA llaman al LLM real). Registra todo
  lo que recibe: la prueba de RNF-02 revisa ese registro para demostrar que ningún dato personal
  llega al modelo.
- `ClienteOllama`: Llama local servido por Ollama. Se implementa en la capa 6.

La IA no toca el dinero: solo clasifica y redacta. Lo que cambia datos lo hace el backend.
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Literal, Protocol

from app.config import get_settings


class ModeloLenguaje(Protocol):
    nombre: str

    def generar(self, sistema: str, mensaje: str) -> AsyncIterator[str]:
        """Redacta la respuesta y la entrega por fragmentos (streaming)."""
        ...

    async def clasificar(self, texto: str) -> dict[str, Any]:
        """Salida JSON: {"intencion": str, "confianza": float, "entidades": dict}."""
        ...


@dataclass(frozen=True)
class LlamadaRegistrada:
    operacion: Literal["generar", "clasificar"]
    sistema: str
    contenido: str


CLASIFICACION_POR_DEFECTO = {"intencion": "fuera_de_dominio", "confianza": 0.5, "entidades": {}}


@dataclass
class LLMFalso:
    """Respuestas fijas. Por defecto clasifica con confianza baja (0.5): sin reglas, se deriva."""

    respuesta: str = "Según la información del banco, puedo ayudarte con eso."
    clasificacion: dict[str, Any] = field(default_factory=lambda: dict(CLASIFICACION_POR_DEFECTO))
    nombre: str = "llm-falso"
    llamadas: list[LlamadaRegistrada] = field(default_factory=list)

    async def generar(self, sistema: str, mensaje: str) -> AsyncIterator[str]:
        self.llamadas.append(LlamadaRegistrada("generar", sistema, mensaje))
        palabras = self.respuesta.split(" ")
        for i, palabra in enumerate(palabras):
            yield palabra if i == 0 else f" {palabra}"

    async def clasificar(self, texto: str) -> dict[str, Any]:
        self.llamadas.append(LlamadaRegistrada("clasificar", "", texto))
        return dict(self.clasificacion)

    def textos_recibidos(self) -> list[str]:
        """Todo lo que llegó al modelo (sistema + contenido), para auditar RNF-02."""
        return [t for llamada in self.llamadas for t in (llamada.sistema, llamada.contenido) if t]


class ClienteOllama:  # pragma: no cover - se implementa en la capa 6
    nombre = "ollama"

    def generar(self, sistema: str, mensaje: str) -> AsyncIterator[str]:
        raise NotImplementedError("El cliente de Ollama se implementa en la capa 6")

    async def clasificar(self, texto: str) -> dict[str, Any]:
        raise NotImplementedError("El cliente de Ollama se implementa en la capa 6")


@lru_cache
def obtener_llm() -> ModeloLenguaje:
    """Dependencia de FastAPI. Las pruebas la reemplazan con app.dependency_overrides."""
    if get_settings().llm_proveedor == "ollama":  # pragma: no cover - capa 6
        return ClienteOllama()
    return LLMFalso()
