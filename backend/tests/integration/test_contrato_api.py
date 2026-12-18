"""Contrato general de la API (sección 9): salud, formato SSE del chat y CORS."""

import uuid

import pytest

from tests.ayudas import API, eventos_sse

ID_INEXISTENTE = str(uuid.uuid4())


async def test_health(cliente_con_sesion):
    respuesta = await cliente_con_sesion.get("/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"ok": True}


@pytest.mark.parametrize(
    ("texto", "evento_extra", "intencion"),
    [
        ("¿cuánto tengo?", None, "consultar_saldo"),
        ("bloquea mi tarjeta [TARJETA_1]", "accion", "bloquear_tarjeta"),
        ("quiero hablar con un asesor", "derivar", None),  # deriva sin pasar por el modelo
    ],
)
async def test_chat_streaming(cliente_con_sesion, texto, evento_extra, intencion):
    creada = await cliente_con_sesion.post(f"{API}/chat/conversaciones")
    assert creada.status_code == 201
    id_conversacion = creada.json()["id_conversacion"]

    respuesta = await cliente_con_sesion.post(
        f"{API}/chat/conversaciones/{id_conversacion}/mensajes", json={"contenido": texto}
    )
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("text/event-stream")

    eventos = eventos_sse(respuesta.text)
    nombres = [nombre for nombre, _ in eventos]
    assert nombres[0] == "meta" and nombres[-1] == "done"
    assert "token" in nombres
    assert eventos[0][1]["intencion"] == intencion
    assert eventos[0][1]["trace_id"]
    if evento_extra:
        assert evento_extra in nombres


async def test_chat_conversacion_inexistente(cliente_con_sesion):
    ruta = f"{API}/chat/conversaciones/{ID_INEXISTENTE}"
    assert (await cliente_con_sesion.get(ruta)).status_code == 404
    mensaje = await cliente_con_sesion.post(f"{ruta}/mensajes", json={"contenido": "hola"})
    assert mensaje.status_code == 404


async def test_cors_permite_solo_el_frontend(cliente_con_sesion):
    def preflight(origen: str) -> dict:
        return {"Origin": origen, "Access-Control-Request-Method": "GET"}

    permitido = await cliente_con_sesion.options(
        f"{API}/cuentas", headers=preflight("http://localhost:5173")
    )
    assert permitido.headers["access-control-allow-origin"] == "http://localhost:5173"
    ajeno = await cliente_con_sesion.options(
        f"{API}/cuentas", headers=preflight("https://malicioso.example")
    )
    assert "access-control-allow-origin" not in ajeno.headers


@pytest.mark.parametrize(
    ("ruta", "metodo", "cabeceras"),
    [
        ("/transferencias", "POST", "authorization,content-type,x-idempotency-key"),
        ("/asesor/derivaciones", "GET", "authorization,x-asesor-key"),
        ("/admin/modelos", "GET", "authorization,x-admin-key"),
    ],
)
async def test_cors_permite_las_cabeceras_propias_de_la_api(
    cliente_con_sesion, ruta, metodo, cabeceras
):
    """Un navegador pregunta antes (preflight) si puede mandar cabeceras propias; sin permiso, la
    bandeja del asesor y el cambio Blue-Green no se pueden usar desde la app."""
    respuesta = await cliente_con_sesion.options(
        f"{API}{ruta}",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": metodo,
            "Access-Control-Request-Headers": cabeceras,
        },
    )
    assert respuesta.status_code == 200
    permitidas = respuesta.headers["access-control-allow-headers"].lower()
    assert all(c in permitidas for c in cabeceras.split(","))
