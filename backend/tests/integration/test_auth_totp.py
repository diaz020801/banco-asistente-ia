"""B1-06: enrolamiento TOTP con QR y verificación del segundo factor."""

import uuid

import pyotp
import pytest
from sqlalchemy import select

from app.models import Cliente, Credencial, Sesion
from app.seguridad.cifrado import descifrar
from app.seguridad.tokens import emitir_token, leer_token
from scripts.semilla import sembrar
from tests.ayudas import (
    API,
    CARLOS,
    bearer,
    enrolar,
    iniciar_sesion_completa,
    secreto_de_uri,
    token_mfa,
    verificar_totp,
)


@pytest.fixture
async def banco(sesion, redis_pruebas):
    await sembrar(sesion)
    return sesion


async def credencial_de_carlos(sesion) -> Credencial:
    sesion.expire_all()
    return await sesion.scalar(
        select(Credencial).join(Cliente).where(Cliente.nombres == CARLOS.nombres)
    )


def codigo_incorrecto(secreto: str) -> str:
    return f"{(int(pyotp.TOTP(secreto).now()) + 1) % 1_000_000:06d}"


async def test_flujo_completo_crea_la_sesion(banco, cliente_http, redis_pruebas):
    token = await token_mfa(cliente_http)
    respuesta = await cliente_http.post(f"{API}/auth/mfa/totp/enrolar", headers=bearer(token))
    assert respuesta.status_code == 200
    assert respuesta.json()["qr_png_base64"]

    acceso = await iniciar_sesion_completa_con(cliente_http, token, respuesta.json())
    payload = leer_token(acceso["access_token"], "sesion")
    assert payload["mfa"] == "totp"
    assert acceso["expira_en_s"] == 900 and acceso["inactividad_max_s"] == 300

    sesion_bd = await banco.scalar(select(Sesion).where(Sesion.jti == payload["jti"]))
    assert sesion_bd is not None and sesion_bd.metodo_mfa == "totp"
    assert 0 < await redis_pruebas.ttl(f"actividad:{payload['jti']}") <= 300


async def iniciar_sesion_completa_con(cliente_http, token: str, enrolamiento: dict) -> dict:
    secreto = secreto_de_uri(enrolamiento["otpauth_uri"])
    respuesta = await verificar_totp(cliente_http, token, pyotp.TOTP(secreto).now())
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


async def test_el_secreto_se_guarda_cifrado_solo_tras_el_primer_codigo(banco, cliente_http):
    token = await token_mfa(cliente_http)
    secreto = await enrolar(cliente_http, token)
    assert (await credencial_de_carlos(banco)).totp_secreto_cifrado is None

    await verificar_totp(cliente_http, token, pyotp.TOTP(secreto).now())
    guardado = (await credencial_de_carlos(banco)).totp_secreto_cifrado
    assert secreto.encode() not in guardado
    assert descifrar(guardado) == secreto


async def test_no_se_puede_enrolar_dos_veces(banco, cliente_http):
    await iniciar_sesion_completa(cliente_http)
    otro_token = await token_mfa(cliente_http)
    respuesta = await cliente_http.post(f"{API}/auth/mfa/totp/enrolar", headers=bearer(otro_token))
    assert respuesta.status_code == 409


async def test_verificar_sin_enrolar_devuelve_400(banco, cliente_http):
    token = await token_mfa(cliente_http)
    assert (await verificar_totp(cliente_http, token, "123456")).status_code == 400


async def test_enrolamiento_pendiente_vencido(banco, cliente_http, redis_pruebas):
    token = await token_mfa(cliente_http)
    secreto = await enrolar(cliente_http, token)
    await redis_pruebas.delete(*await redis_pruebas.keys("totp_pendiente:*"))
    respuesta = await verificar_totp(cliente_http, token, pyotp.TOTP(secreto).now())
    assert respuesta.status_code == 400


async def test_el_mismo_codigo_no_sirve_dos_veces(banco, cliente_http):
    token = await token_mfa(cliente_http)
    secreto = await enrolar(cliente_http, token)
    codigo = pyotp.TOTP(secreto).now()
    assert (await verificar_totp(cliente_http, token, codigo)).status_code == 200

    otro_token = await token_mfa(cliente_http)
    repetido = await verificar_totp(cliente_http, otro_token, codigo)
    assert repetido.status_code == 401
    assert repetido.json()["detail"] == "Código incorrecto"


async def test_el_token_mfa_no_sirve_despues_de_usarlo(banco, cliente_http):
    token = await token_mfa(cliente_http)
    secreto = await enrolar(cliente_http, token)
    assert (await verificar_totp(cliente_http, token, pyotp.TOTP(secreto).now())).status_code == 200
    reusado = await cliente_http.post(f"{API}/auth/mfa/totp/enrolar", headers=bearer(token))
    assert reusado.status_code == 401


async def test_tres_codigos_malos_bloquean(banco, cliente_http):
    token = await token_mfa(cliente_http)
    secreto = await enrolar(cliente_http, token)
    malo = codigo_incorrecto(secreto)
    assert (await verificar_totp(cliente_http, token, malo)).status_code == 401
    assert (await verificar_totp(cliente_http, token, malo)).status_code == 401
    assert (await verificar_totp(cliente_http, token, malo)).status_code == 403
    # Bloqueado: el código correcto tampoco entra.
    correcto = await verificar_totp(cliente_http, token, pyotp.TOTP(secreto).now())
    assert correcto.status_code == 403


@pytest.mark.parametrize(
    "cabeceras",
    [
        {},
        bearer("no.es.un.jwt"),
        bearer(emitir_token(uuid.uuid4(), "mfa_pendiente", -1).token),
        bearer(emitir_token(uuid.uuid4(), "sesion", 60).token),
    ],
    ids=["sin_token", "basura", "vencido", "token_de_sesion"],
)
async def test_mfa_sin_token_mfa_valido_devuelve_401(banco, cliente_http, cabeceras):
    for ruta in ("/auth/mfa/totp/enrolar", "/auth/mfa/totp"):
        respuesta = await cliente_http.post(
            f"{API}{ruta}", json={"codigo": "123456"}, headers=cabeceras
        )
        assert respuesta.status_code == 401, ruta
        assert respuesta.headers["www-authenticate"] == "Bearer"
