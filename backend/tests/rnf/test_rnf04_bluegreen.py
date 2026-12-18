"""RNF-04 (Mantenibilidad / Modificabilidad, ISO/IEC 25010).

Meta: actualizar el modelo de IA con 0 conversaciones interrumpidas.

Escenario: 50 conversaciones abiertas con el modelo azul. A mitad de camino, mientras esas 50
envían su segundo mensaje, el administrador activa el verde. Se verifica que:
  - las 50 terminan todos sus mensajes con su evento `done` (0 interrumpidas);
  - todos sus mensajes los respondió el azul (drenado: terminan con el modelo con que empezaron);
  - las conversaciones nuevas, creadas después del cambio, usan el verde.

Aquí corre con LLMFalso (CI). La versión con Ollama real es qa/medir_rnf04_bluegreen.py.
"""

import asyncio

import pytest
from sqlalchemy import select

from app.main import app
from app.models import ModeloIA
from app.services.ia.llm import LLMFalso, obtener_fabrica_llm
from tests.ayudas import API, eventos_sse
from tests.conftest import CLAVE_ADMIN_PRUEBAS

CONVERSACIONES = 50
NUEVAS = 10
PREGUNTA = "¿Qué tasa paga el plazo fijo a 360 días?"  # informativa: la responde el modelo


@pytest.fixture
def fabrica():
    llms: dict[str, LLMFalso] = {}

    def crear(nombre: str) -> LLMFalso:
        return llms.setdefault(nombre, LLMFalso(nombre=nombre, respuesta=f"Responde {nombre}."))

    app.dependency_overrides[obtener_fabrica_llm] = lambda: crear
    yield llms
    app.dependency_overrides.pop(obtener_fabrica_llm, None)


async def nueva_conversacion(cliente_http) -> str:
    respuesta = await cliente_http.post(f"{API}/chat/conversaciones")
    return respuesta.json()["id_conversacion"]


async def mensaje(cliente_http, id_conversacion: str) -> dict:
    """Resultado de un mensaje: si terminó con `done` y qué modelo respondió."""
    try:
        respuesta = await cliente_http.post(
            f"{API}/chat/conversaciones/{id_conversacion}/mensajes", json={"contenido": PREGUNTA}
        )
        eventos = dict(eventos_sse(respuesta.text)) if respuesta.status_code == 200 else {}
    except Exception as error:  # noqa: BLE001 - cualquier fallo cuenta como interrupción
        return {"completo": False, "error": repr(error)}
    texto = "".join(d["texto"] for n, d in eventos_sse(respuesta.text) if n == "token")
    return {
        "completo": respuesta.status_code == 200 and "done" in eventos,
        "color": eventos.get("meta", {}).get("modelo", {}).get("color"),
        "texto": texto,
    }


async def ronda(cliente_http, conversaciones: list[str]) -> list[dict]:
    return await asyncio.gather(*(mensaje(cliente_http, c) for c in conversaciones))


async def test_cambio_de_modelo_con_0_conversaciones_interrumpidas(
    cliente_con_sesion, sesion, fabrica
):
    verde = await sesion.scalar(select(ModeloIA).where(ModeloIA.color == "verde"))
    abiertas = [await nueva_conversacion(cliente_con_sesion) for _ in range(CONVERSACIONES)]

    primera = await ronda(cliente_con_sesion, abiertas)
    # A mitad de camino: el cambio ocurre MIENTRAS las 50 envían su segundo mensaje.
    *segunda, cambio = await asyncio.gather(
        *(mensaje(cliente_con_sesion, c) for c in abiertas),
        cliente_con_sesion.post(
            f"{API}/admin/modelos/{verde.id_modelo}/activar",
            headers={"X-Admin-Key": CLAVE_ADMIN_PRUEBAS},
        ),
    )
    tercera = await ronda(cliente_con_sesion, abiertas)
    nuevas = [await nueva_conversacion(cliente_con_sesion) for _ in range(NUEVAS)]
    de_nuevas = await ronda(cliente_con_sesion, nuevas)

    assert cambio.status_code == 200 and cambio.json()["color"] == "verde"

    por_conversacion = list(zip(primera, segunda, tercera, strict=True))
    interrumpidas = sum(not all(m["completo"] for m in msgs) for msgs in por_conversacion)
    print(  # noqa: T201
        f"\nRNF-04: {CONVERSACIONES} conversaciones en curso durante el cambio azul → verde; "
        f"interrumpidas: {interrumpidas}; nuevas con el verde: "
        f"{sum(m['color'] == 'verde' for m in de_nuevas)}/{NUEVAS}"
    )
    assert interrumpidas == 0

    # Drenado: las que estaban en curso terminan con el azul, incluso después del cambio.
    assert {m["color"] for msgs in por_conversacion for m in msgs} == {"azul"}
    assert {m["texto"] for msgs in por_conversacion for m in msgs} == {"Responde llama3.1:8b."}
    # Las nuevas usan el verde.
    assert all(m["completo"] and m["color"] == "verde" for m in de_nuevas)
    assert {m["texto"] for m in de_nuevas} == {"Responde banco-verde."}


async def test_reversion_inmediata_al_azul(cliente_con_sesion, sesion, fabrica):
    """Si el verde falla en producción, volver al azul es la misma llamada."""
    modelos = {m.color: m for m in await sesion.scalars(select(ModeloIA))}
    cabeceras = {"X-Admin-Key": CLAVE_ADMIN_PRUEBAS}
    for color in ("verde", "azul"):
        ruta = f"{API}/admin/modelos/{modelos[color].id_modelo}/activar"
        assert (await cliente_con_sesion.post(ruta, headers=cabeceras)).status_code == 200
    conversacion = await nueva_conversacion(cliente_con_sesion)
    assert (await mensaje(cliente_con_sesion, conversacion))["color"] == "azul"
