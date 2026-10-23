"""Contrato de la API (sección 9) contra los endpoints mock, ya con sesión válida."""

import json
import uuid

import pytest

from app import mocks

API = "/api/v1"
TOTP = {"metodo": "totp", "codigo_totp": "123456"}
ID_INEXISTENTE = str(uuid.uuid4())


def eventos_sse(cuerpo: str) -> list[tuple[str, dict]]:
    eventos = []
    for bloque in cuerpo.replace("\r\n", "\n").strip().split("\n\n"):
        campos = dict(linea.split(": ", 1) for linea in bloque.split("\n") if ": " in linea)
        eventos.append((campos["event"], json.loads(campos["data"])))
    return eventos


async def test_health(cliente_con_sesion):
    respuesta = await cliente_con_sesion.get("/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"ok": True}


async def test_mocks_de_biometria(cliente_con_sesion):
    """Mocks hasta B1-08."""
    dispositivo = await cliente_con_sesion.post(
        f"{API}/auth/dispositivos", json={"nombre": "Mi celular", "codigo_totp": "123456"}
    )
    assert dispositivo.status_code == 201

    desafio = await cliente_con_sesion.post(
        f"{API}/auth/biometria/desafio",
        json={"id_dispositivo": dispositivo.json()["id_dispositivo"]},
    )
    assert desafio.status_code == 200

    verificar = await cliente_con_sesion.post(
        f"{API}/auth/biometria/verificar",
        json={"id_desafio": desafio.json()["id_desafio"], "firma": "a" * 64},
    )
    assert verificar.status_code == 200

    assert (await cliente_con_sesion.post(f"{API}/auth/logout")).status_code == 204


async def test_posicion_consolidada_con_saldo_exacto(cliente_con_sesion):
    respuesta = await cliente_con_sesion.get(f"{API}/cuentas")
    assert respuesta.status_code == 200
    cuentas = respuesta.json()["cuentas"]
    assert {c["moneda"] for c in cuentas} == {"PEN", "USD"}
    assert cuentas[0]["saldo"] == "4850.75"  # Decimal viaja como texto, sin redondeo de float


async def test_movimientos(cliente_con_sesion):
    ruta = f"{API}/cuentas/{mocks.ID_CUENTA_PEN}/movimientos"
    assert len((await cliente_con_sesion.get(ruta, params={"limite": 2})).json()) == 2
    assert (await cliente_con_sesion.get(ruta, params={"limite": 0})).status_code == 422
    desde = mocks.AHORA.isoformat()
    assert len((await cliente_con_sesion.get(ruta, params={"desde": desde})).json()) == 1
    ruta_inexistente = f"{API}/cuentas/{ID_INEXISTENTE}/movimientos"
    assert (await cliente_con_sesion.get(ruta_inexistente)).status_code == 404


async def test_tarjetas_y_bloqueo(cliente_con_sesion):
    tarjetas = (await cliente_con_sesion.get(f"{API}/tarjetas")).json()
    assert tarjetas[0]["ultimos4"] == "7890"

    cuerpo = {"tipo": "bloqueo_temporal", "step_up": TOTP}
    ruta = f"{API}/tarjetas/{mocks.ID_TARJETA}/bloqueo"
    respuesta = await cliente_con_sesion.post(ruta, json=cuerpo)
    assert respuesta.json()["estado"] == "bloqueo_temporal"

    sin_step_up = await cliente_con_sesion.post(ruta, json={"tipo": "bloqueada"})
    assert sin_step_up.status_code == 422
    inexistente = await cliente_con_sesion.post(
        f"{API}/tarjetas/{ID_INEXISTENTE}/bloqueo", json=cuerpo
    )
    assert inexistente.status_code == 404


async def test_titular(cliente_con_sesion):
    ruta = f"{API}/transferencias/titular"
    assert (await cliente_con_sesion.get(ruta, params={"cci": "0" * 20})).status_code == 200
    assert (await cliente_con_sesion.get(ruta, params={"cci": "123"})).status_code == 422


def transferencia(**cambios) -> dict:
    return {
        "id_cuenta_origen": str(mocks.ID_CUENTA_PEN),
        "cci_destino": "0" * 20,
        "monto": "100.00",
        "moneda": "PEN",
        "step_up": TOTP,
    } | cambios


async def test_transferencias(cliente_con_sesion):
    ruta = f"{API}/transferencias"
    cabecera = {"X-Idempotency-Key": str(uuid.uuid4())}

    creada = await cliente_con_sesion.post(ruta, json=transferencia(), headers=cabecera)
    assert creada.status_code == 201
    assert creada.json()["saldo_resultante"] == "4750.75"

    assert (await cliente_con_sesion.post(ruta, json=transferencia())).status_code == 422
    sin_saldo = await cliente_con_sesion.post(
        ruta, json=transferencia(monto="99999.00"), headers=cabecera
    )
    assert sin_saldo.status_code == 400
    otra_cuenta = transferencia(id_cuenta_origen=ID_INEXISTENTE)
    assert (
        await cliente_con_sesion.post(ruta, json=otra_cuenta, headers=cabecera)
    ).status_code == 404


@pytest.mark.parametrize(
    ("texto", "evento_extra", "intencion"),
    [
        ("¿cuánto tengo?", None, "consultar_saldo"),
        ("bloquea mi tarjeta [TARJETA_1]", "accion", "bloquear_tarjeta"),
        ("quiero hablar con un asesor", "derivar", "fuera_de_dominio"),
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


async def test_chat_historial_y_confirmacion(cliente_con_sesion):
    historial = await cliente_con_sesion.get(f"{API}/chat/conversaciones/{mocks.ID_CONVERSACION}")
    assert len(historial.json()["mensajes"]) == 2

    ruta = f"{API}/chat/acciones/{mocks.ID_ACCION}/confirmar"
    assert (await cliente_con_sesion.post(ruta, json=TOTP)).json()["estado"] == "confirmada"
    otra = f"{API}/chat/acciones/{ID_INEXISTENTE}/confirmar"
    assert (await cliente_con_sesion.post(otra, json=TOTP)).status_code == 404


async def test_asesor(cliente_con_sesion):
    derivaciones = (await cliente_con_sesion.get(f"{API}/asesor/derivaciones")).json()
    assert derivaciones[0]["estado"] == "pendiente"

    ruta = f"{API}/asesor/derivaciones/{mocks.ID_DERIVACION}/mensajes"
    respuesta = await cliente_con_sesion.post(ruta, json={"contenido": "Hola, soy Martín"})
    assert respuesta.status_code == 201 and respuesta.json()["rol"] == "asesor"
    otra = f"{API}/asesor/derivaciones/{ID_INEXISTENTE}/mensajes"
    assert (await cliente_con_sesion.post(otra, json={"contenido": "x"})).status_code == 404


async def test_admin_modelos(cliente_con_sesion):
    modelos = (await cliente_con_sesion.get(f"{API}/admin/modelos")).json()
    assert {m["color"] for m in modelos} == {"azul", "verde"}

    activar = await cliente_con_sesion.post(f"{API}/admin/modelos/{mocks.ID_MODELO_VERDE}/activar")
    assert activar.json()["activo"] is True
    otra = await cliente_con_sesion.post(f"{API}/admin/modelos/{ID_INEXISTENTE}/activar")
    assert otra.status_code == 404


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
