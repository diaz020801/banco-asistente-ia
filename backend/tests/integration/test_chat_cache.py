"""Caché semántica dentro del chat y precalentamiento (RNF-01)."""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.main import app
from app.models import ModeloIA
from app.services.ia import cache, embeddings, precalentamiento
from app.services.ia.embeddings import (
    EmbeddingsFalso,
    EmbeddingsNoDisponiblesError,
    obtener_embeddings,
)
from app.services.ia.llm import LLMFalso, obtener_fabrica_llm
from tests.ayudas import API, eventos_sse
from tests.conftest import CLAVE_ADMIN_PRUEBAS

PREGUNTA = "¿Qué tasa paga el plazo fijo a 360 días?"


class EmbeddingsCaidos:
    async def embeber(self, texto: str) -> list[float]:
        raise EmbeddingsNoDisponiblesError("ollama apagado")


@pytest.fixture
def llm():
    falso = LLMFalso(respuesta="La TEA del plazo fijo a 360 días es 4,5 %.")
    app.dependency_overrides[obtener_fabrica_llm] = lambda: lambda nombre: falso
    app.dependency_overrides[obtener_embeddings] = EmbeddingsFalso
    yield falso
    app.dependency_overrides.pop(obtener_fabrica_llm, None)
    app.dependency_overrides.pop(obtener_embeddings, None)


async def preguntar(cliente_http, texto: str) -> dict:
    conversacion = (await cliente_http.post(f"{API}/chat/conversaciones")).json()
    respuesta = await cliente_http.post(
        f"{API}/chat/conversaciones/{conversacion['id_conversacion']}/mensajes",
        json={"contenido": texto},
    )
    eventos = eventos_sse(respuesta.text)
    texto_respuesta = "".join(d["texto"] for n, d in eventos if n == "token")
    return {"done": dict(eventos)["done"], "texto": texto_respuesta}


async def test_la_segunda_vez_responde_la_cache_sin_el_modelo(cliente_con_sesion, llm):
    primera = await preguntar(cliente_con_sesion, PREGUNTA)
    assert primera["done"]["origen"] == "llm"
    llamadas = len(llm.llamadas)

    segunda = await preguntar(cliente_con_sesion, "que tasa paga el plazo fijo a 360 dias")
    assert segunda["done"]["origen"] == "cache"
    assert segunda["texto"] == primera["texto"]
    assert len(llm.llamadas) == llamadas  # el modelo no se usó


async def test_pregunta_que_las_reglas_no_entienden_tampoco_pasa_por_el_modelo(
    cliente_con_sesion, llm
):
    """La caché se consulta ANTES de clasificar con el LLM (~600 ms con Ollama)."""
    llm.clasificacion = {"intencion": "consulta_producto", "confianza": 0.9}
    pregunta = "¿Qué hago si olvidé mi clave de internet?"
    assert (await preguntar(cliente_con_sesion, pregunta))["done"]["origen"] == "llm"
    llamadas = len(llm.llamadas)
    assert (await preguntar(cliente_con_sesion, pregunta))["done"]["origen"] == "cache"
    assert len(llm.llamadas) == llamadas  # ni clasificar ni generar


async def test_otro_plazo_no_usa_la_respuesta_cacheada(cliente_con_sesion, llm):
    await preguntar(cliente_con_sesion, PREGUNTA)
    otra = await preguntar(cliente_con_sesion, "¿Qué tasa paga el plazo fijo a 180 días?")
    assert otra["done"]["origen"] == "llm"


async def test_lo_critico_y_lo_personal_nunca_se_cachea(cliente_con_sesion, llm, redis_pruebas):
    for _ in range(2):
        saldo = await preguntar(cliente_con_sesion, "¿cuánta plata tengo?")
        assert saldo["done"]["origen"] == "plantilla"
        personal = await preguntar(cliente_con_sesion, f"mi dni es 45678912. {PREGUNTA}")
        assert personal["done"]["origen"] == "llm"
    assert await redis_pruebas.keys("cache:*") == []


async def test_sin_embeddings_no_inventa_responde_con_plantilla(cliente_con_sesion, llm):
    """Sin embeddings no hay caché ni RAG: el modelo NO responde sin documentos oficiales."""
    app.dependency_overrides[obtener_embeddings] = EmbeddingsCaidos
    for _ in range(2):
        respuesta = await preguntar(cliente_con_sesion, PREGUNTA)
        assert respuesta["done"]["origen"] == "plantilla"
        assert "No tengo información oficial" in respuesta["texto"]
    assert [ll for ll in llm.llamadas if ll.operacion == "generar"] == []


async def test_si_el_modelo_falla_no_se_cachea_el_aviso(cliente_con_sesion, llm, redis_pruebas):
    from app.services.ia.llm import RESPUESTA_SIN_MODELO

    llm.respuesta = RESPUESTA_SIN_MODELO
    await preguntar(cliente_con_sesion, PREGUNTA)
    assert await redis_pruebas.keys("cache:*") == []


async def test_misma_firma_pero_texto_distinto_no_acierta(redis_pruebas):
    emb = EmbeddingsFalso()
    vector = await emb.embeber("tasa del plazo fijo")
    await cache.guardar(redis_pruebas, cache.Consulta("azul:1.0", "a", "#", vector), "respuesta")
    lejano = await emb.embeber("horario de las agencias del banco")
    assert await cache.buscar(redis_pruebas, cache.Consulta("azul:1.0", "b", "#", lejano)) is None


# ---------------------------------------------------------------- precalentamiento


async def test_precalentar_guarda_las_frecuentes_una_sola_vez(sesion, token_sesion, redis_pruebas):
    llm = LLMFalso(respuesta="Respuesta frecuente.")
    emb = EmbeddingsFalso()
    total = len(precalentamiento.PREGUNTAS_FRECUENTES)
    assert await precalentamiento.precalentar(lambda n: llm, emb, redis_pruebas) == total
    assert await precalentamiento.precalentar(lambda n: llm, emb, redis_pruebas) == 0  # ya están
    assert len([ll for ll in llm.llamadas if ll.operacion == "generar"]) == total


async def test_precalentar_sin_modelo_activo_o_con_ollama_caido(
    sesion, token_sesion, redis_pruebas
):
    from app.services.ia.llm import RESPUESTA_SIN_MODELO

    caido = LLMFalso(respuesta=RESPUESTA_SIN_MODELO)
    assert (
        await precalentamiento.precalentar(lambda n: caido, EmbeddingsFalso(), redis_pruebas) == 0
    )

    await sesion.execute(ModeloIA.__table__.update().values(activo=False))
    await sesion.commit()
    assert (
        await precalentamiento.precalentar(lambda n: caido, EmbeddingsFalso(), redis_pruebas) == 0
    )


async def test_al_arrancar_y_al_activar_otro_modelo_se_precalienta(
    cliente_con_sesion, sesion, monkeypatch, llm
):
    from app.config import get_settings

    llamadas = []
    monkeypatch.setattr(get_settings(), "precalentar", True)
    monkeypatch.setattr(
        "app.main.precalentar_en_segundo_plano", lambda *a: llamadas.append("arranque")
    )
    monkeypatch.setattr(
        "app.routers.admin.precalentar_en_segundo_plano", lambda *a: llamadas.append("activar")
    )
    async with app.router.lifespan_context(app):
        pass
    verde = await sesion.scalar(select(ModeloIA).where(ModeloIA.color == "verde"))
    await cliente_con_sesion.post(
        f"{API}/admin/modelos/{verde.id_modelo}/activar",
        headers={"X-Admin-Key": CLAVE_ADMIN_PRUEBAS},
    )
    assert llamadas == ["arranque", "activar"]


async def test_la_tarea_en_segundo_plano_termina(sesion, token_sesion, redis_pruebas):
    tarea = precalentamiento.precalentar_en_segundo_plano(
        lambda n: LLMFalso(), EmbeddingsFalso(), redis_pruebas
    )
    assert await tarea == len(precalentamiento.PREGUNTAS_FRECUENTES)


def test_con_ollama_se_usan_embeddings_reales(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("LLM_PROVEEDOR", "ollama")
    get_settings.cache_clear()
    embeddings.obtener_embeddings.cache_clear()
    try:
        assert isinstance(obtener_embeddings(), embeddings.EmbeddingsOllama)
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
        embeddings.obtener_embeddings.cache_clear()


async def test_cliente_http_sin_precalentar_no_dispara_nada():
    """ASGITransport no corre el lifespan: las pruebas no lanzan tareas en segundo plano."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://x") as cliente:
        assert (await cliente.get("/health")).status_code == 200
