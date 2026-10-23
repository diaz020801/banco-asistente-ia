from app.services.ia.llm import LLMFalso, obtener_llm


async def test_llm_falso_genera_por_fragmentos_y_registra():
    llm = LLMFalso(respuesta="Hola cliente del banco")
    fragmentos = [f async for f in llm.generar("sistema", "pregunta")]
    assert fragmentos == ["Hola", " cliente", " del", " banco"]
    assert "".join(fragmentos) == "Hola cliente del banco"
    assert llm.textos_recibidos() == ["sistema", "pregunta"]


async def test_llm_falso_clasifica_con_confianza_baja_por_defecto():
    llm = LLMFalso()
    resultado = await llm.clasificar("algo raro")
    assert resultado["confianza"] < 0.8
    resultado["intencion"] = "cambiado"  # devuelve una copia
    assert (await llm.clasificar("x"))["intencion"] == "fuera_de_dominio"
    assert llm.textos_recibidos() == ["algo raro", "x"]


def test_por_defecto_se_usa_el_llm_falso():
    assert obtener_llm().nombre == "llm-falso"


def test_con_proveedor_ollama_se_usa_el_cliente_real(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("LLM_PROVEEDOR", "ollama")
    monkeypatch.setenv("OLLAMA_MODELO", "llama3.2:3b")
    get_settings.cache_clear()
    obtener_llm.cache_clear()
    try:
        assert obtener_llm().nombre == "ollama:llama3.2:3b"
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
        obtener_llm.cache_clear()
