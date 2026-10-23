"""B1-09: bloqueo de tarjeta con step-up TOTP, bitácora y trace_id."""

import uuid

import pytest
from sqlalchemy import select

from app.models import BitacoraAuditoria, Cliente, Cuenta, Tarjeta
from scripts.semilla import CLIENTES, numero_tarjeta
from tests.ayudas import API, codigo_incorrecto, codigo_step_up

ULTIMOS4_CARLOS = numero_tarjeta(CLIENTES[0].prefijo_tarjeta)[-4:]


async def tarjeta_de(sesion, nombres: str) -> Tarjeta:
    sesion.expire_all()
    return await sesion.scalar(
        select(Tarjeta).join(Cuenta).join(Cliente).where(Cliente.nombres == nombres)
    )


async def bloquear(cliente_http, id_tarjeta, tipo: str, step_up: dict):
    return await cliente_http.post(
        f"{API}/tarjetas/{id_tarjeta}/bloqueo", json={"tipo": tipo, "step_up": step_up}
    )


@pytest.fixture
async def tarjeta_carlos(sesion, totp_carlos) -> Tarjeta:
    return await tarjeta_de(sesion, "Carlos")


async def test_bloqueo_temporal_y_luego_definitivo(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos, tarjeta_carlos
):
    id_tarjeta = tarjeta_carlos.id_tarjeta
    paso1 = await bloquear(
        cliente_con_sesion,
        id_tarjeta,
        "bloqueo_temporal",
        await codigo_step_up(redis_pruebas, totp_carlos),
    )
    assert paso1.status_code == 200
    assert paso1.json()["estado"] == "bloqueo_temporal"
    assert paso1.json()["ultimos4"] == ULTIMOS4_CARLOS

    paso2 = await bloquear(
        cliente_con_sesion,
        id_tarjeta,
        "bloqueada",
        await codigo_step_up(redis_pruebas, totp_carlos),
    )
    assert paso2.json()["estado"] == "bloqueada"
    assert (await tarjeta_de(sesion, "Carlos")).estado == "bloqueada"


@pytest.mark.parametrize(
    ("inicial", "pedido"),
    [
        ("bloqueada", "bloqueada"),
        ("bloqueada", "bloqueo_temporal"),
        ("bloqueo_temporal", "bloqueo_temporal"),
    ],
)
async def test_transiciones_no_permitidas_son_409(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos, tarjeta_carlos, inicial, pedido
):
    tarjeta_carlos.estado = inicial
    await sesion.commit()
    respuesta = await bloquear(
        cliente_con_sesion,
        tarjeta_carlos.id_tarjeta,
        pedido,
        await codigo_step_up(redis_pruebas, totp_carlos),
    )
    assert respuesta.status_code == 409
    assert (await tarjeta_de(sesion, "Carlos")).estado == inicial


async def test_bitacora_con_trace_id_y_sin_datos_personales(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos, tarjeta_carlos
):
    respuesta = await bloquear(
        cliente_con_sesion,
        tarjeta_carlos.id_tarjeta,
        "bloqueo_temporal",
        await codigo_step_up(redis_pruebas, totp_carlos),
    )
    trace_id = respuesta.headers["x-trace-id"]
    fila = await sesion.scalar(
        select(BitacoraAuditoria).where(BitacoraAuditoria.trace_id == trace_id)
    )
    assert fila.accion == "bloquear_tarjeta"
    assert fila.detalle_json["estado_nuevo"] == "bloqueo_temporal"
    texto = str(fila.detalle_json)
    assert ULTIMOS4_CARLOS not in texto and CLIENTES[0].documento not in texto
    assert fila.ip_hash is not None and len(fila.ip_hash) == 64


async def test_codigo_incorrecto_es_403_y_no_cambia_nada(
    cliente_con_sesion, sesion, totp_carlos, tarjeta_carlos
):
    respuesta = await bloquear(
        cliente_con_sesion,
        tarjeta_carlos.id_tarjeta,
        "bloqueada",
        {"metodo": "totp", "codigo_totp": codigo_incorrecto(totp_carlos)},
    )
    assert respuesta.status_code == 403
    assert (await tarjeta_de(sesion, "Carlos")).estado == "activa"
    # La sesión sigue viva: un step-up fallido no es un 401.
    assert (await cliente_con_sesion.get(f"{API}/cuentas")).status_code == 200


async def test_tres_step_up_fallidos_bloquean_y_cierran_la_sesion(
    cliente_con_sesion, totp_carlos, tarjeta_carlos
):
    malo = {"metodo": "totp", "codigo_totp": codigo_incorrecto(totp_carlos)}
    for esperado in (403, 403, 403):
        respuesta = await bloquear(cliente_con_sesion, tarjeta_carlos.id_tarjeta, "bloqueada", malo)
        assert respuesta.status_code == esperado
    assert "bloqueado" in respuesta.json()["detail"]
    assert (await cliente_con_sesion.get(f"{API}/cuentas")).status_code == 401


async def test_huella_con_desafio_inexistente_es_403(
    cliente_con_sesion, totp_carlos, tarjeta_carlos
):
    prueba = {"metodo": "biometria", "id_desafio": str(uuid.uuid4()), "firma": "a" * 64}
    respuesta = await bloquear(cliente_con_sesion, tarjeta_carlos.id_tarjeta, "bloqueada", prueba)
    assert respuesta.status_code == 403


async def test_tarjeta_de_otro_cliente_es_404(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos
):
    tarjeta_ana = await tarjeta_de(sesion, "Ana María")
    for id_tarjeta in (tarjeta_ana.id_tarjeta, uuid.uuid4()):
        respuesta = await bloquear(
            cliente_con_sesion,
            id_tarjeta,
            "bloqueada",
            await codigo_step_up(redis_pruebas, totp_carlos),
        )
        assert respuesta.status_code == 404
    assert (await tarjeta_de(sesion, "Ana María")).estado == "activa"


async def test_sin_step_up_es_422(cliente_con_sesion, tarjeta_carlos):
    respuesta = await cliente_con_sesion.post(
        f"{API}/tarjetas/{tarjeta_carlos.id_tarjeta}/bloqueo", json={"tipo": "bloqueada"}
    )
    assert respuesta.status_code == 422
