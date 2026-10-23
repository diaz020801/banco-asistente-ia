"""B1-13: registro Blue-Green, clave de admin, prueba de humo y cambio atómico (RNF-04)."""

import asyncio
import uuid

import pytest
from sqlalchemy import select

from app.main import app
from app.models import BitacoraAuditoria, Conversacion, ModeloIA
from app.services.ia import modelos
from app.services.ia.llm import RESPUESTA_SIN_MODELO, LLMFalso, obtener_fabrica_llm
from tests.ayudas import API
from tests.conftest import CLAVE_ADMIN_PRUEBAS

ADMIN = {"X-Admin-Key": CLAVE_ADMIN_PRUEBAS}


@pytest.fixture
def fabrica():
    """Un LLMFalso por modelo; cada prueba puede cambiar cómo responde cada uno."""
    llms: dict[str, LLMFalso] = {}

    def crear(nombre: str) -> LLMFalso:
        return llms.setdefault(nombre, LLMFalso(nombre=nombre))

    app.dependency_overrides[obtener_fabrica_llm] = lambda: crear
    yield llms
    app.dependency_overrides.pop(obtener_fabrica_llm, None)


async def modelo(sesion, color: str) -> ModeloIA:
    return await sesion.scalar(
        select(ModeloIA).where(ModeloIA.color == color).execution_options(populate_existing=True)
    )


async def activar(cliente_http, sesion, color: str, cabeceras=ADMIN):
    destino = await modelo(sesion, color)
    return await cliente_http.post(
        f"{API}/admin/modelos/{destino.id_modelo}/activar", headers=cabeceras
    )


@pytest.mark.parametrize("cabeceras", [{}, {"X-Admin-Key": "clave-equivocada"}])
async def test_sin_clave_de_admin_es_403(cliente_con_sesion, sesion, fabrica, cabeceras):
    assert (
        await cliente_con_sesion.get(f"{API}/admin/modelos", headers=cabeceras)
    ).status_code == 403
    assert (await activar(cliente_con_sesion, sesion, "verde", cabeceras)).status_code == 403
    assert (await modelo(sesion, "azul")).activo is True


async def test_sin_clave_configurada_nadie_entra(cliente_con_sesion, monkeypatch):
    from app.config import get_settings

    monkeypatch.delenv("ADMIN_CLAVE_B64")
    get_settings.cache_clear()
    try:
        respuesta = await cliente_con_sesion.get(f"{API}/admin/modelos", headers=ADMIN)
        assert respuesta.status_code == 403
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


async def test_listar_modelos(cliente_con_sesion, fabrica):
    respuesta = await cliente_con_sesion.get(f"{API}/admin/modelos", headers=ADMIN)
    datos = {m["color"]: m for m in respuesta.json()}
    assert datos["azul"]["nombre"] == "llama3.1:8b" and datos["azul"]["activo"] is True
    assert datos["verde"]["nombre"] == "banco-verde" and datos["verde"]["activo"] is False


async def test_activar_verde_y_volver_al_azul(cliente_con_sesion, sesion, fabrica):
    respuesta = await activar(cliente_con_sesion, sesion, "verde")
    assert respuesta.status_code == 200 and respuesta.json()["activo"] is True
    assert (await modelo(sesion, "verde")).activo and not (await modelo(sesion, "azul")).activo
    assert "banco-verde" in fabrica  # la prueba de humo se corrió contra el verde

    bitacora = await sesion.scalar(
        select(BitacoraAuditoria).where(BitacoraAuditoria.accion == "activar_modelo")
    )
    assert bitacora.detalle_json == {"anterior": "azul", "nuevo": "verde", "version": "1.1"}

    # Reversión inmediata: la misma llamada.
    assert (await activar(cliente_con_sesion, sesion, "azul")).status_code == 200
    assert (await modelo(sesion, "azul")).activo and not (await modelo(sesion, "verde")).activo


async def test_activar_el_que_ya_esta_activo_no_hace_nada(cliente_con_sesion, sesion, fabrica):
    assert (await activar(cliente_con_sesion, sesion, "azul")).status_code == 200
    assert fabrica == {}  # ni siquiera corre la prueba de humo


async def test_modelo_inexistente_es_404(cliente_con_sesion, fabrica):
    ruta = f"{API}/admin/modelos/{uuid.uuid4()}/activar"
    assert (await cliente_con_sesion.post(ruta, headers=ADMIN)).status_code == 404


@pytest.mark.parametrize(
    "llm_roto",
    [
        LLMFalso(respuesta=RESPUESTA_SIN_MODELO),
        LLMFalso(respuesta=""),
        LLMFalso(clasificacion={"intencion": "inventada", "confianza": 1}),
    ],
    ids=["ollama_caido", "sin_texto", "clasificacion_invalida"],
)
async def test_si_la_prueba_de_humo_falla_no_se_cambia_nada(
    cliente_con_sesion, sesion, fabrica, llm_roto
):
    fabrica["banco-verde"] = llm_roto
    respuesta = await activar(cliente_con_sesion, sesion, "verde")
    assert respuesta.status_code == 503 and "No se cambió el modelo" in respuesta.json()["detail"]
    assert (await modelo(sesion, "azul")).activo and not (await modelo(sesion, "verde")).activo


async def test_prueba_de_humo_con_tiempo_limite(monkeypatch):
    class Colgado(LLMFalso):
        async def clasificar(self, texto):
            await asyncio.sleep(1)
            return {}

    monkeypatch.setattr(modelos, "TIEMPO_MAXIMO_HUMO_S", 0.01)
    with pytest.raises(modelos.PruebaDeHumoFallidaError, match="no respondió"):
        await modelos.prueba_de_humo(Colgado())


async def test_modelo_para_conversacion(sesion, token_sesion):
    from app.models import Cliente

    azul = await modelo(sesion, "azul")
    id_carlos = await sesion.scalar(select(Cliente.id_cliente).where(Cliente.nombres == "Carlos"))
    conversacion = Conversacion(id_cliente=id_carlos, id_modelo=azul.id_modelo)
    sesion.add(conversacion)
    await sesion.commit()
    encontrado = await modelos.modelo_para_conversacion(sesion, conversacion.id_conversacion)
    assert encontrado.color == "azul"
    assert (await modelos.modelo_activo(sesion)).color == "azul"
