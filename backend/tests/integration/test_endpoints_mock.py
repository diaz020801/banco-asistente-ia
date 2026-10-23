"""Contrato de la API (sección 9) contra los endpoints mock de la capa 1."""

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


def login(**cambios) -> dict:
    return {
        "tipo_documento": "DNI",
        "documento": "45678912",
        "numero_tarjeta": "4557891234567890",
        "clave": "123456",
        "id_teclado": str(uuid.uuid4()),
    } | cambios


async def test_health(cliente_http):
    respuesta = await cliente_http.get("/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"ok": True}


async def test_teclado_trae_los_10_digitos(cliente_http):
    respuesta = await cliente_http.get(f"{API}/auth/teclado")
    assert respuesta.status_code == 200
    assert sorted(respuesta.json()["digitos"]) == list(range(10))


async def test_flujo_login_y_totp(cliente_http):
    respuesta = await cliente_http.post(f"{API}/auth/login", json=login())
    assert respuesta.status_code == 200
    assert respuesta.json()["metodos_mfa"] == ["totp", "biometria"]

    respuesta = await cliente_http.post(f"{API}/auth/mfa/totp", json={"codigo": "123456"})
    assert respuesta.status_code == 200
    assert respuesta.json()["token_type"] == "bearer"
    assert respuesta.json()["inactividad_max_s"] == 300


@pytest.mark.parametrize(
    ("ruta", "cuerpo"),
    [("/auth/login", login(clave="000000")), ("/auth/mfa/totp", {"codigo": "000000"})],
)
async def test_valores_rechazados_devuelven_401(cliente_http, ruta, cuerpo):
    respuesta = await cliente_http.post(f"{API}{ruta}", json=cuerpo)
    assert respuesta.status_code == 401


async def test_login_invalido_devuelve_422(cliente_http):
    respuesta = await cliente_http.post(f"{API}/auth/login", json=login(clave="12"))
    assert respuesta.status_code == 422


async def test_resto_de_auth(cliente_http):
    enrolar = await cliente_http.post(f"{API}/auth/mfa/totp/enrolar")
    assert enrolar.json()["otpauth_uri"].startswith("otpauth://totp/")

    dispositivo = await cliente_http.post(
        f"{API}/auth/dispositivos", json={"nombre": "Mi celular", "codigo_totp": "123456"}
    )
    assert dispositivo.status_code == 201

    desafio = await cliente_http.post(
        f"{API}/auth/biometria/desafio",
        json={"id_dispositivo": dispositivo.json()["id_dispositivo"]},
    )
    assert desafio.status_code == 200

    verificar = await cliente_http.post(
        f"{API}/auth/biometria/verificar",
        json={"id_desafio": desafio.json()["id_desafio"], "firma": "a" * 64},
    )
    assert verificar.status_code == 200

    assert (await cliente_http.post(f"{API}/auth/logout")).status_code == 204


async def test_posicion_consolidada_con_saldo_exacto(cliente_http):
    respuesta = await cliente_http.get(f"{API}/cuentas")
    assert respuesta.status_code == 200
    cuentas = respuesta.json()["cuentas"]
    assert {c["moneda"] for c in cuentas} == {"PEN", "USD"}
    assert cuentas[0]["saldo"] == "4850.75"  # Decimal viaja como texto, sin redondeo de float


async def test_movimientos(cliente_http):
    ruta = f"{API}/cuentas/{mocks.ID_CUENTA_PEN}/movimientos"
    assert len((await cliente_http.get(ruta, params={"limite": 2})).json()) == 2
    assert (await cliente_http.get(ruta, params={"limite": 0})).status_code == 422
    desde = mocks.AHORA.isoformat()
    assert len((await cliente_http.get(ruta, params={"desde": desde})).json()) == 1
    ruta_inexistente = f"{API}/cuentas/{ID_INEXISTENTE}/movimientos"
    assert (await cliente_http.get(ruta_inexistente)).status_code == 404


async def test_tarjetas_y_bloqueo(cliente_http):
    tarjetas = (await cliente_http.get(f"{API}/tarjetas")).json()
    assert tarjetas[0]["ultimos4"] == "7890"

    cuerpo = {"tipo": "bloqueo_temporal", "step_up": TOTP}
    ruta = f"{API}/tarjetas/{mocks.ID_TARJETA}/bloqueo"
    respuesta = await cliente_http.post(ruta, json=cuerpo)
    assert respuesta.json()["estado"] == "bloqueo_temporal"

    sin_step_up = await cliente_http.post(ruta, json={"tipo": "bloqueada"})
    assert sin_step_up.status_code == 422
    inexistente = await cliente_http.post(f"{API}/tarjetas/{ID_INEXISTENTE}/bloqueo", json=cuerpo)
    assert inexistente.status_code == 404


async def test_titular(cliente_http):
    ruta = f"{API}/transferencias/titular"
    assert (await cliente_http.get(ruta, params={"cci": "0" * 20})).status_code == 200
    assert (await cliente_http.get(ruta, params={"cci": "123"})).status_code == 422


def transferencia(**cambios) -> dict:
    return {
        "id_cuenta_origen": str(mocks.ID_CUENTA_PEN),
        "cci_destino": "0" * 20,
        "monto": "100.00",
        "moneda": "PEN",
        "step_up": TOTP,
    } | cambios


async def test_transferencias(cliente_http):
    ruta = f"{API}/transferencias"
    cabecera = {"X-Idempotency-Key": str(uuid.uuid4())}

    creada = await cliente_http.post(ruta, json=transferencia(), headers=cabecera)
    assert creada.status_code == 201
    assert creada.json()["saldo_resultante"] == "4750.75"

    assert (await cliente_http.post(ruta, json=transferencia())).status_code == 422
    sin_saldo = await cliente_http.post(
        ruta, json=transferencia(monto="99999.00"), headers=cabecera
    )
    assert sin_saldo.status_code == 400
    otra_cuenta = transferencia(id_cuenta_origen=ID_INEXISTENTE)
    assert (await cliente_http.post(ruta, json=otra_cuenta, headers=cabecera)).status_code == 404


@pytest.mark.parametrize(
    ("texto", "evento_extra", "intencion"),
    [
        ("¿cuánto tengo?", None, "consultar_saldo"),
        ("bloquea mi tarjeta [TARJETA_1]", "accion", "bloquear_tarjeta"),
        ("quiero hablar con un asesor", "derivar", "fuera_de_dominio"),
    ],
)
async def test_chat_streaming(cliente_http, texto, evento_extra, intencion):
    creada = await cliente_http.post(f"{API}/chat/conversaciones")
    assert creada.status_code == 201
    id_conversacion = creada.json()["id_conversacion"]

    respuesta = await cliente_http.post(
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


async def test_chat_conversacion_inexistente(cliente_http):
    ruta = f"{API}/chat/conversaciones/{ID_INEXISTENTE}"
    assert (await cliente_http.get(ruta)).status_code == 404
    mensaje = await cliente_http.post(f"{ruta}/mensajes", json={"contenido": "hola"})
    assert mensaje.status_code == 404


async def test_chat_historial_y_confirmacion(cliente_http):
    historial = await cliente_http.get(f"{API}/chat/conversaciones/{mocks.ID_CONVERSACION}")
    assert len(historial.json()["mensajes"]) == 2

    ruta = f"{API}/chat/acciones/{mocks.ID_ACCION}/confirmar"
    assert (await cliente_http.post(ruta, json=TOTP)).json()["estado"] == "confirmada"
    otra = f"{API}/chat/acciones/{ID_INEXISTENTE}/confirmar"
    assert (await cliente_http.post(otra, json=TOTP)).status_code == 404


async def test_asesor(cliente_http):
    derivaciones = (await cliente_http.get(f"{API}/asesor/derivaciones")).json()
    assert derivaciones[0]["estado"] == "pendiente"

    ruta = f"{API}/asesor/derivaciones/{mocks.ID_DERIVACION}/mensajes"
    respuesta = await cliente_http.post(ruta, json={"contenido": "Hola, soy Martín"})
    assert respuesta.status_code == 201 and respuesta.json()["rol"] == "asesor"
    otra = f"{API}/asesor/derivaciones/{ID_INEXISTENTE}/mensajes"
    assert (await cliente_http.post(otra, json={"contenido": "x"})).status_code == 404


async def test_admin_modelos(cliente_http):
    modelos = (await cliente_http.get(f"{API}/admin/modelos")).json()
    assert {m["color"] for m in modelos} == {"azul", "verde"}

    activar = await cliente_http.post(f"{API}/admin/modelos/{mocks.ID_MODELO_VERDE}/activar")
    assert activar.json()["activo"] is True
    otra = await cliente_http.post(f"{API}/admin/modelos/{ID_INEXISTENTE}/activar")
    assert otra.status_code == 404


async def test_cors_permite_solo_el_frontend(cliente_http):
    def preflight(origen: str) -> dict:
        return {"Origin": origen, "Access-Control-Request-Method": "GET"}

    permitido = await cliente_http.options(
        f"{API}/cuentas", headers=preflight("http://localhost:5173")
    )
    assert permitido.headers["access-control-allow-origin"] == "http://localhost:5173"
    ajeno = await cliente_http.options(
        f"{API}/cuentas", headers=preflight("https://malicioso.example")
    )
    assert "access-control-allow-origin" not in ajeno.headers
