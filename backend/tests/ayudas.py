"""Funciones de apoyo compartidas por las pruebas de autenticación."""

from urllib.parse import parse_qs, urlparse

import pyotp
from httpx import AsyncClient

from scripts.semilla import CLAVE_PRUEBA, CLIENTES, numero_tarjeta

API = "/api/v1"
CARLOS = CLIENTES[0]


def posiciones_de(digitos: list[int], clave: str) -> list[int]:
    """Traduce la clave a las posiciones que tocaría el cliente en el teclado mostrado."""
    return [digitos.index(int(caracter)) for caracter in clave]


async def cuerpo_login(cliente_http: AsyncClient, clave: str = CLAVE_PRUEBA, **cambios) -> dict:
    """Pide un teclado nuevo y arma el cuerpo del login de Carlos con esa clave."""
    teclado = (await cliente_http.get(f"{API}/auth/teclado")).json()
    return {
        "tipo_documento": CARLOS.tipo_documento,
        "documento": CARLOS.documento,
        "numero_tarjeta": numero_tarjeta(CARLOS.prefijo_tarjeta),
        "id_teclado": teclado["id_teclado"],
        "posiciones": posiciones_de(teclado["digitos"], clave),
    } | cambios


async def login(cliente_http: AsyncClient, clave: str = CLAVE_PRUEBA, **cambios):
    cuerpo = await cuerpo_login(cliente_http, clave, **cambios)
    return await cliente_http.post(f"{API}/auth/login", json=cuerpo)


def eventos_sse(cuerpo: str) -> list[tuple[str, dict]]:
    """[(nombre_del_evento, datos)] de una respuesta SSE."""
    import json

    eventos = []
    for bloque in cuerpo.replace("\r\n", "\n").strip().split("\n\n"):
        campos = dict(linea.split(": ", 1) for linea in bloque.split("\n") if ": " in linea)
        eventos.append((campos["event"], json.loads(campos["data"])))
    return eventos


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def token_mfa(cliente_http: AsyncClient) -> str:
    respuesta = await login(cliente_http)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["token_mfa"]


def secreto_de_uri(uri: str) -> str:
    return parse_qs(urlparse(uri).query)["secret"][0]


async def enrolar(cliente_http: AsyncClient, token: str) -> str:
    """Enrola el TOTP y devuelve el secreto, como lo haría Google Authenticator con el QR."""
    respuesta = await cliente_http.post(f"{API}/auth/mfa/totp/enrolar", headers=bearer(token))
    assert respuesta.status_code == 200, respuesta.text
    return secreto_de_uri(respuesta.json()["otpauth_uri"])


async def verificar_totp(cliente_http: AsyncClient, token: str, codigo: str):
    return await cliente_http.post(
        f"{API}/auth/mfa/totp", json={"codigo": codigo}, headers=bearer(token)
    )


async def codigo_step_up(redis, secreto: str) -> dict:
    """PruebaMFA con el código TOTP actual.

    Borra el registro anti-replay para poder confirmar varias operaciones dentro de los mismos
    30 s en una prueba (en la vida real el cliente esperaría el siguiente código).
    """
    claves = await redis.keys("totp_ultimo:*")
    if claves:
        await redis.delete(*claves)
    return {"metodo": "totp", "codigo_totp": pyotp.TOTP(secreto).now()}


def codigo_incorrecto(secreto: str) -> str:
    return f"{(int(pyotp.TOTP(secreto).now()) + 1) % 1_000_000:06d}"


async def iniciar_sesion_completa(cliente_http: AsyncClient) -> str:
    """Login + enrolamiento + TOTP por la API. Devuelve el token de sesión."""
    token = await token_mfa(cliente_http)
    secreto = await enrolar(cliente_http, token)
    respuesta = await verificar_totp(cliente_http, token, pyotp.TOTP(secreto).now())
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["access_token"]
