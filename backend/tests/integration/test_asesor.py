"""B2-12: bandeja del asesor humano (derivación por confianza < 0.80, RNF-05)."""

import uuid

import pytest
from sqlalchemy import select

from app.main import app
from app.models import BitacoraAuditoria, Conversacion, Derivacion, Mensaje
from app.services.ia.llm import LLMFalso, obtener_fabrica_llm
from tests.ayudas import API, eventos_sse
from tests.conftest import CLAVE_ASESOR_PRUEBAS

ASESOR = {"X-Asesor-Key": CLAVE_ASESOR_PRUEBAS}
BANDEJA = f"{API}/asesor/derivaciones"


@pytest.fixture
def llm():
    falso = LLMFalso()  # confianza 0.5: lo que las reglas no entienden se deriva
    app.dependency_overrides[obtener_fabrica_llm] = lambda: lambda nombre: falso
    yield falso
    app.dependency_overrides.pop(obtener_fabrica_llm, None)


async def chatear(cliente_http, id_conversacion: str, texto: str) -> dict:
    respuesta = await cliente_http.post(
        f"{API}/chat/conversaciones/{id_conversacion}/mensajes", json={"contenido": texto}
    )
    return dict(eventos_sse(respuesta.text))


@pytest.fixture
async def derivada(cliente_con_sesion, llm) -> dict:
    """Una conversación derivada: el cliente escribe algo que el asistente no entiende."""
    conversacion = (await cliente_con_sesion.post(f"{API}/chat/conversaciones")).json()
    id_conversacion = conversacion["id_conversacion"]
    eventos = await chatear(
        cliente_con_sesion, id_conversacion, "tengo un problema raro, mi dni es 45678912"
    )
    assert "derivar" in eventos
    derivaciones = (await cliente_con_sesion.get(BANDEJA, headers=ASESOR)).json()
    return {"conversacion": id_conversacion, "derivacion": derivaciones[0]["id_derivacion"]}


@pytest.mark.parametrize("cabeceras", [{}, {"X-Asesor-Key": "otra"}])
async def test_sin_clave_de_asesor_es_403(cliente_con_sesion, cabeceras):
    assert (await cliente_con_sesion.get(BANDEJA, headers=cabeceras)).status_code == 403


async def test_bandeja_con_historial_enmascarado(cliente_con_sesion, derivada):
    bandeja = (await cliente_con_sesion.get(BANDEJA, headers=ASESOR)).json()
    assert len(bandeja) == 1
    item = bandeja[0]
    assert item["estado"] == "pendiente" and "0.50" in item["motivo"]
    contenidos = [m["contenido_enmascarado"] for m in item["mensajes"]]
    assert "tengo un problema raro, mi dni es [DNI_1]" in contenidos
    assert not any("45678912" in c for c in contenidos)


async def test_el_asesor_responde_y_el_cliente_lo_ve(cliente_con_sesion, derivada, sesion):
    ruta = f"{BANDEJA}/{derivada['derivacion']}/mensajes"
    respuesta = await cliente_con_sesion.post(
        ruta, json={"contenido": "Hola, soy Martín. Escríbeme al 987654321"}, headers=ASESOR
    )
    assert respuesta.status_code == 201
    assert respuesta.json()["rol"] == "asesor"
    assert "987654321" not in respuesta.json()["contenido_enmascarado"]  # también se enmascara

    historial = (
        await cliente_con_sesion.get(f"{API}/chat/conversaciones/{derivada['conversacion']}")
    ).json()
    assert historial["mensajes"][-1]["rol"] == "asesor"
    estado = await sesion.scalar(
        select(Derivacion.estado).where(
            Derivacion.id_derivacion == uuid.UUID(derivada["derivacion"])
        )
    )
    assert estado == "atendida"
    assert await sesion.scalar(
        select(BitacoraAuditoria).where(BitacoraAuditoria.accion == "asesor_responde")
    )


async def test_mientras_esta_derivada_la_ia_no_responde(cliente_con_sesion, derivada, llm):
    llamadas = len(llm.llamadas)
    eventos = await chatear(cliente_con_sesion, derivada["conversacion"], "¿sigue ahí?")
    assert eventos["done"]["origen"] == "asesor"
    assert len(llm.llamadas) == llamadas


async def test_cerrar_devuelve_la_conversacion_al_asistente(cliente_con_sesion, derivada, sesion):
    ruta = f"{BANDEJA}/{derivada['derivacion']}/cerrar"
    respuesta = await cliente_con_sesion.post(ruta, headers=ASESOR)
    assert respuesta.status_code == 200 and respuesta.json()["estado"] == "cerrada"
    estado = await sesion.scalar(
        select(Conversacion.estado).where(
            Conversacion.id_conversacion == uuid.UUID(derivada["conversacion"])
        )
    )
    assert estado == "activa"
    eventos = await chatear(cliente_con_sesion, derivada["conversacion"], "¿cuánta plata tengo?")
    assert eventos["meta"]["intencion"] == "consultar_saldo"

    # Ya cerrada: ni se responde ni se vuelve a cerrar; y sale de la bandeja abierta.
    assert (await cliente_con_sesion.post(ruta, headers=ASESOR)).status_code == 409
    mensaje = f"{BANDEJA}/{derivada['derivacion']}/mensajes"
    assert (
        await cliente_con_sesion.post(mensaje, json={"contenido": "x"}, headers=ASESOR)
    ).status_code == 409
    assert (await cliente_con_sesion.get(BANDEJA, headers=ASESOR)).json() == []
    cerradas = await cliente_con_sesion.get(BANDEJA, params={"estado": "cerrada"}, headers=ASESOR)
    assert len(cerradas.json()) == 1


async def test_derivacion_inexistente_es_404(cliente_con_sesion):
    ruta = f"{BANDEJA}/{uuid.uuid4()}"
    assert (
        await cliente_con_sesion.post(f"{ruta}/mensajes", json={"contenido": "x"}, headers=ASESOR)
    ).status_code == 404
    assert (await cliente_con_sesion.post(f"{ruta}/cerrar", headers=ASESOR)).status_code == 404


async def test_mensajes_del_asesor_guardan_origen(cliente_con_sesion, derivada, sesion):
    await cliente_con_sesion.post(
        f"{BANDEJA}/{derivada['derivacion']}/mensajes", json={"contenido": "Hola"}, headers=ASESOR
    )
    fila = await sesion.scalar(select(Mensaje).where(Mensaje.rol == "asesor"))
    assert fila.origen == "asesor" and fila.trace_id
