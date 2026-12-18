import base64
import uuid

import jwt
import pytest

from app.seguridad.tokens import ALGORITMO, TokenInvalidoError, emitir_token, leer_token

ID_CLIENTE = uuid.uuid4()
SECRETO_PRUEBAS = b"j" * 32  # el mismo que fija conftest.py


def test_token_valido_se_lee():
    emitido = emitir_token(ID_CLIENTE, "sesion", 60, mfa="totp")
    payload = leer_token(emitido.token, "sesion")
    assert payload["sub"] == str(ID_CLIENTE)
    assert payload["jti"] == emitido.jti
    assert payload["mfa"] == "totp"


def test_token_de_otro_tipo_se_rechaza():
    emitido = emitir_token(ID_CLIENTE, "mfa_pendiente", 60)
    with pytest.raises(TokenInvalidoError):
        leer_token(emitido.token, "sesion")


def test_token_vencido_se_rechaza():
    emitido = emitir_token(ID_CLIENTE, "sesion", -1)
    with pytest.raises(TokenInvalidoError):
        leer_token(emitido.token, "sesion")


def test_token_firmado_con_otra_clave_se_rechaza():
    payload = leer_token(emitir_token(ID_CLIENTE, "sesion", 60).token, "sesion")
    falso = jwt.encode(payload, b"x" * 32, algorithm=ALGORITMO)
    with pytest.raises(TokenInvalidoError):
        leer_token(falso, "sesion")


def test_token_sin_firma_alg_none_se_rechaza():
    payload = leer_token(emitir_token(ID_CLIENTE, "sesion", 60).token, "sesion")
    sin_firma = jwt.encode(payload, None, algorithm="none")
    with pytest.raises(TokenInvalidoError):
        leer_token(sin_firma, "sesion")


def test_token_con_payload_alterado_se_rechaza():
    cabecera, cuerpo, firma = emitir_token(ID_CLIENTE, "sesion", 60).token.split(".")
    datos = base64.urlsafe_b64decode(cuerpo + "==").replace(
        str(ID_CLIENTE).encode(), str(uuid.uuid4()).encode()
    )
    cuerpo_alterado = base64.urlsafe_b64encode(datos).decode().rstrip("=")
    with pytest.raises(TokenInvalidoError):
        leer_token(f"{cabecera}.{cuerpo_alterado}.{firma}", "sesion")


def test_token_sin_claims_obligatorios_se_rechaza():
    incompleto = jwt.encode({"sub": str(ID_CLIENTE)}, SECRETO_PRUEBAS, algorithm=ALGORITMO)
    with pytest.raises(TokenInvalidoError):
        leer_token(incompleto, "sesion")
