"""Caché semántica (RNF-01): acierta lo repetido y NUNCA mezcla preguntas distintas."""

import json

import httpx
import pytest

from app.services.ia import cache
from app.services.ia.embeddings import (
    EmbeddingsFalso,
    EmbeddingsNoDisponiblesError,
    EmbeddingsOllama,
)

AZUL = "azul:1.0"


async def consulta(texto: str, modelo: str = AZUL) -> cache.Consulta:
    vector = await EmbeddingsFalso().embeber(texto)
    return cache.Consulta(modelo, texto, cache.firma_entidades(texto), vector)


async def guardada(redis, texto: str, respuesta: str, modelo: str = AZUL) -> None:
    await cache.guardar(redis, await consulta(texto, modelo), respuesta)


async def test_misma_pregunta_y_otra_muy_parecida_aciertan(redis_pruebas):
    await guardada(redis_pruebas, "¿Qué tasa paga el plazo fijo a 360 días?", "La TEA es 4,5 %.")
    for parecida in (
        "¿Qué tasa paga el plazo fijo a 360 días?",
        "que tasa paga el plazo fijo a 360 dias",
    ):
        assert (await cache.buscar(redis_pruebas, await consulta(parecida))).respuesta == (
            "La TEA es 4,5 %."
        )


@pytest.mark.parametrize(
    "distinta",
    [
        "¿Qué tasa paga el plazo fijo a 180 días?",  # otro plazo
        "¿Qué tasa paga el plazo fijo a 360 días en dólares?",  # otra moneda
        "¿Cuáles son los requisitos para abrir una cuenta?",  # otra pregunta
    ],
)
async def test_preguntas_distintas_no_comparten_respuesta(redis_pruebas, distinta):
    await guardada(redis_pruebas, "¿Qué tasa paga el plazo fijo a 360 días?", "La TEA es 4,5 %.")
    assert await cache.buscar(redis_pruebas, await consulta(distinta)) is None


async def test_el_cambio_de_modelo_invalida_la_cache(redis_pruebas):
    await guardada(redis_pruebas, "¿Cobran mantenimiento?", "No cobramos mantenimiento.")
    assert (
        await cache.buscar(redis_pruebas, await consulta("¿Cobran mantenimiento?", "verde:1.1"))
        is None
    )


async def test_entradas_vencidas_se_limpian(redis_pruebas):
    await guardada(redis_pruebas, "¿Cobran mantenimiento?", "No.")
    for clave in await redis_pruebas.keys("cache:informativa:azul:1.0:e:*"):
        await redis_pruebas.delete(clave)  # como si hubieran pasado 24 h
    assert await cache.buscar(redis_pruebas, await consulta("¿Cobran mantenimiento?")) is None
    assert await redis_pruebas.zcard("cache:informativa:azul:1.0:indice") == 0


async def test_maximo_de_entradas(redis_pruebas, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "cache_max_entradas", 3)
    for i in range(5):
        await guardada(redis_pruebas, f"pregunta numero {i} sobre tasas", f"respuesta {i}")
    assert await redis_pruebas.zcard("cache:informativa:azul:1.0:indice") == 3
    entradas = [await redis_pruebas.get(k) for k in await redis_pruebas.keys("cache:*:e:*")]
    respuestas = sorted(json.loads(e)["respuesta"] for e in entradas)
    assert respuestas == ["respuesta 2", "respuesta 3", "respuesta 4"]  # salen las más antiguas


def test_firma_de_entidades():
    assert cache.firma_entidades("plazo fijo a 360 días") == cache.firma_entidades(
        "PLAZO FIJO A 360 DIAS"
    )
    assert cache.firma_entidades("a 180 días") != cache.firma_entidades("a 360 días")
    assert cache.firma_entidades("en soles") != cache.firma_entidades("en dólares")
    assert cache.firma_entidades("¿cómo solicito un préstamo?") == cache.firma_entidades(
        "requisitos de un préstamo"
    )  # "solicito" no es "soles"


def test_preguntas_con_datos_personales_no_se_cachean():
    assert cache.es_cacheable("¿qué tasa paga el plazo fijo?")
    assert not cache.es_cacheable("mi dni es [DNI_1], ¿qué tasa paga el plazo fijo?")


async def test_embeddings_ollama_en_cpu():
    recibidos = []

    def manejador(peticion: httpx.Request) -> httpx.Response:
        import json

        recibidos.append(json.loads(peticion.content))
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2, 0.3]]})

    emb = EmbeddingsOllama("http://ollama", transporte=httpx.MockTransport(manejador))
    assert await emb.embeber("hola") == [0.1, 0.2, 0.3]
    assert recibidos[0]["model"] == "bge-m3" and recibidos[0]["options"] == {"num_gpu": 0}


async def test_embeddings_ollama_caido():
    emb = EmbeddingsOllama(
        "http://ollama", transporte=httpx.MockTransport(lambda _: httpx.Response(500))
    )
    with pytest.raises(EmbeddingsNoDisponiblesError):
        await emb.embeber("hola")
