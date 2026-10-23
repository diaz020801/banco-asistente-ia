"""Interfaz del modelo de lenguaje y sus dos implementaciones.

- `LLMFalso`: determinista, para pytest y el CI (los tests NUNCA llaman al LLM real). Registra todo
  lo que recibe: la prueba de RNF-02 revisa ese registro para demostrar que ningún dato personal
  llega al modelo.
- `ClienteOllama`: Llama local servido por Ollama (on-premise).

La IA no toca el dinero: solo clasifica y redacta. Lo que cambia datos lo hace el backend.
"""

import json
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Literal, Protocol

import httpx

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


SISTEMA_CLASIFICADOR = """Clasificas mensajes de clientes de un banco peruano. Responde SOLO JSON.
Intenciones:
- consultar_saldo: cuánto dinero tiene, saldo, plata disponible.
- consultar_movimientos: movimientos, compras, gastos, depósitos recibidos, historial.
- transferir: enviar, transferir, mandar o depositar dinero a otra cuenta.
- bloquear_tarjeta: bloquear, perdió, le robaron o clonaron la tarjeta.
- consulta_producto: tasas, comisiones, requisitos, horarios, cómo abrir o pedir productos.
- saludo: saludos, agradecimientos o despedidas.
- fuera_de_dominio: cualquier otra cosa.
"confianza" va de 0 a 1: usa menos de 0.8 si el mensaje es ambiguo o pide dos cosas.
Los datos personales aparecen como marcadores, por ejemplo [CCI_1] o [DNI_1]."""

ESQUEMA_CLASIFICACION = {
    "type": "object",
    "properties": {
        "intencion": {
            "type": "string",
            "enum": [
                "consultar_saldo",
                "consultar_movimientos",
                "transferir",
                "bloquear_tarjeta",
                "consulta_producto",
                "saludo",
                "fuera_de_dominio",
            ],
        },
        "confianza": {"type": "number"},
    },
    "required": ["intencion", "confianza"],
}

RESPUESTA_SIN_MODELO = "No pude consultar esa información ahora. Intenta de nuevo en unos minutos."


class ClienteOllama:
    """Llama local servido por Ollama (on-premise: ningún texto sale de la máquina, RNF-02).

    - `generar`: /api/chat en streaming, respuesta corta (num_predict) y modelo residente en
      memoria (keep_alive) para no pagar el arranque en frío (RNF-01).
    - `clasificar`: salida JSON con esquema y temperatura 0 (RNF-05).
    Si Ollama falla, `clasificar` devuelve {} (el clasificador deriva) y `generar` un aviso fijo.
    """

    def __init__(
        self,
        url: str,
        modelo: str,
        keep_alive: str = "30m",
        max_tokens: int = 150,
        transporte: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.nombre = f"ollama:{modelo}"
        self.modelo = modelo
        self.keep_alive = keep_alive
        self.max_tokens = max_tokens
        self._http = httpx.AsyncClient(
            base_url=url, timeout=httpx.Timeout(60, connect=3), transport=transporte
        )

    def _cuerpo(self, sistema: str, mensaje: str, **extra: Any) -> dict[str, Any]:
        return {
            "model": self.modelo,
            "messages": [
                {"role": "system", "content": sistema},
                {"role": "user", "content": mensaje},
            ],
            "keep_alive": self.keep_alive,
            **extra,
        }

    async def generar(self, sistema: str, mensaje: str) -> AsyncIterator[str]:
        opciones = {"num_predict": self.max_tokens, "temperature": 0.3}
        cuerpo = self._cuerpo(sistema, mensaje, stream=True, options=opciones)
        try:
            async with self._http.stream("POST", "/api/chat", json=cuerpo) as respuesta:
                respuesta.raise_for_status()
                async for linea in respuesta.aiter_lines():
                    if linea and (texto := json.loads(linea).get("message", {}).get("content")):
                        yield texto
        except httpx.HTTPError:
            yield RESPUESTA_SIN_MODELO

    async def clasificar(self, texto: str) -> dict[str, Any]:
        cuerpo = self._cuerpo(
            SISTEMA_CLASIFICADOR,
            texto,
            stream=False,
            format=ESQUEMA_CLASIFICACION,
            options={"temperature": 0, "num_predict": 60},
        )
        try:
            respuesta = await self._http.post("/api/chat", json=cuerpo)
            respuesta.raise_for_status()
            salida = json.loads(respuesta.json()["message"]["content"])
        except (httpx.HTTPError, KeyError, ValueError):
            return {}
        return salida if isinstance(salida, dict) else {}


FabricaLLM = Callable[[str], ModeloLenguaje]


@lru_cache(maxsize=8)
def llm_para_modelo(nombre: str) -> ModeloLenguaje:
    """Un cliente por modelo (Blue-Green, RNF-04): el nombre sale de `modelo_ia`."""
    ajustes = get_settings()
    if ajustes.llm_proveedor == "ollama":
        return ClienteOllama(
            ajustes.ollama_url, nombre, ajustes.ollama_keep_alive, ajustes.ollama_max_tokens
        )
    return LLMFalso(nombre=f"llm-falso:{nombre}")


def obtener_fabrica_llm() -> FabricaLLM:
    """Dependencia de FastAPI. Las pruebas la reemplazan con app.dependency_overrides."""
    return llm_para_modelo
