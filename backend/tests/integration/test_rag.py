"""RAG sobre los documentos oficiales (RNF-05): carga, búsqueda, fuentes y "sin información"."""

import shutil

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.main import app
from app.models import DocumentoRAG, FragmentoRAG
from app.services.ia import precalentamiento, rag
from app.services.ia.embeddings import EmbeddingsFalso, obtener_embeddings
from app.services.ia.llm import LLMFalso, obtener_fabrica_llm
from tests.ayudas import API, eventos_sse


@pytest.fixture
def llm():
    falso = LLMFalso(respuesta="El plazo fijo a 360 días paga 4,50 %. (Fuente: Tarifario)")
    app.dependency_overrides[obtener_fabrica_llm] = lambda: lambda nombre: falso
    app.dependency_overrides[obtener_embeddings] = EmbeddingsFalso
    yield falso
    app.dependency_overrides.pop(obtener_fabrica_llm, None)
    app.dependency_overrides.pop(obtener_embeddings, None)


async def preguntar(cliente_http, texto: str) -> tuple[dict, str]:
    conversacion = (await cliente_http.post(f"{API}/chat/conversaciones")).json()
    respuesta = await cliente_http.post(
        f"{API}/chat/conversaciones/{conversacion['id_conversacion']}/mensajes",
        json={"contenido": texto},
    )
    eventos = eventos_sse(respuesta.text)
    return dict(eventos)["done"], "".join(d["texto"] for n, d in eventos if n == "token")


def test_trocear_por_secciones():
    texto = (
        "# Tarifario\n\nIntro del banco.\n\n## Plazo fijo\n\nPaga 4,5 %.\n\n## CTS\n\nPaga 5 %.\n"
    )
    documento = rag.trocear(texto, "tarifario.md", "bge-m3")
    assert documento.titulo == "Tarifario"
    assert documento.fragmentos == [
        "Tarifario. Intro del banco.",
        "Tarifario — Plazo fijo: Paga 4,5 %.",
        "Tarifario — CTS: Paga 5 %.",
    ]
    assert documento.version != rag.trocear(texto, "tarifario.md", "otro-modelo").version


async def test_carga_idempotente_y_actualizacion(sesion, tmp_path):
    for archivo in rag.CARPETA_DOCUMENTOS.glob("*.md"):
        shutil.copy(archivo, tmp_path)
    emb = EmbeddingsFalso()
    primera = await rag.cargar_documentos(sesion, emb, tmp_path)
    assert set(primera.values()) == {"nuevo"} and len(primera) == 4
    fragmentos = await sesion.scalar(select(func.count()).select_from(FragmentoRAG))
    assert fragmentos >= 20

    assert set((await rag.cargar_documentos(sesion, emb, tmp_path)).values()) == {"sin_cambios"}

    version_antes = await rag.version_documentos(sesion)
    faq = tmp_path / "preguntas_frecuentes.md"
    faq.write_text(faq.read_text(encoding="utf-8") + "\n## Nueva\n\nTexto nuevo.\n", "utf-8")
    tercera = await rag.cargar_documentos(sesion, emb, tmp_path)
    assert tercera["preguntas_frecuentes.md"] == "actualizado"
    assert await rag.version_documentos(sesion) != version_antes
    assert await sesion.scalar(select(func.count()).select_from(DocumentoRAG)) == 4
    assert await sesion.scalar(select(func.count()).select_from(FragmentoRAG)) == fragmentos + 1


async def test_sin_documentos(sesion):
    assert await rag.version_documentos(sesion) == rag.SIN_DOCUMENTOS


async def test_la_respuesta_usa_los_fragmentos_y_cita_la_fuente(cliente_con_sesion, llm):
    done, texto = await preguntar(cliente_con_sesion, "¿Qué tasa paga el plazo fijo a 360 días?")
    assert done["origen"] == "llm"
    assert "Tarifario de tasas y comisiones" in done["fuentes"]
    generar = [ll for ll in llm.llamadas if ll.operacion == "generar"][-1]
    assert generar.sistema == rag.SISTEMA_RAG
    assert "Fragmentos oficiales" in generar.contenido and "4,50 %" in generar.contenido
    assert texto == llm.respuesta


async def test_la_guia_de_la_app_responde_como_cerrar_una_cuenta(cliente_con_sesion, llm):
    """Pruebas en el celular (25/10/2026): faltaba un documento sobre la app y cerrar cuentas."""
    done, _ = await preguntar(cliente_con_sesion, "¿Cómo cierro o elimino mi cuenta?")
    assert "Guía de la app y del asistente" in done["fuentes"]
    generar = [ll for ll in llm.llamadas if ll.operacion == "generar"][-1]
    assert "presentando tu DNI" in generar.contenido


async def test_si_nada_es_relevante_no_inventa(cliente_con_sesion, llm, monkeypatch):
    monkeypatch.setattr(get_settings(), "rag_distancia_maxima", 0.0)
    done, texto = await preguntar(cliente_con_sesion, "¿Tienen seguro vehicular?")
    assert done["origen"] == "plantilla" and done["fuentes"] == []
    assert "No tengo información oficial" in texto
    assert [ll for ll in llm.llamadas if ll.operacion == "generar"] == []


async def test_la_cache_devuelve_tambien_las_fuentes(cliente_con_sesion, llm):
    await preguntar(cliente_con_sesion, "¿Qué tasa paga el plazo fijo a 360 días?")
    done, _ = await preguntar(cliente_con_sesion, "que tasa paga el plazo fijo a 360 dias")
    assert done["origen"] == "cache"
    assert "Tarifario de tasas y comisiones" in done["fuentes"]


async def test_recargar_documentos_invalida_la_cache(cliente_con_sesion, sesion, llm, tmp_path):
    pregunta = "¿Qué tasa paga el plazo fijo a 360 días?"
    await preguntar(cliente_con_sesion, pregunta)
    for archivo in rag.CARPETA_DOCUMENTOS.glob("*.md"):
        shutil.copy(archivo, tmp_path)
    tarifario = tmp_path / "tarifario.md"
    tarifario.write_text(tarifario.read_text(encoding="utf-8").replace("4,50", "4,75"), "utf-8")
    await rag.cargar_documentos(sesion, EmbeddingsFalso(), tmp_path)
    done, _ = await preguntar(cliente_con_sesion, pregunta)
    assert done["origen"] == "llm"  # la respuesta vieja (4,50 %) ya no se reutiliza


async def test_precalentar_no_cachea_lo_que_los_documentos_no_cubren(
    sesion, token_sesion, redis_pruebas, monkeypatch
):
    monkeypatch.setattr(get_settings(), "rag_distancia_maxima", 0.0)
    llm = LLMFalso()
    assert await precalentamiento.precalentar(lambda n: llm, EmbeddingsFalso(), redis_pruebas) == 0
    assert llm.llamadas == []
