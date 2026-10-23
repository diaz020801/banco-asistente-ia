"""RNF-03 (Seguridad / Autenticidad, ISO/IEC 25010).

Meta: 100 % de las consultas sobre cuentas con sesión verificada (MFA) y expiración tras 5 minutos
de inactividad.

Las rutas se descubren solas recorriendo `app.routes`: una ruta nueva queda cubierta sin tocar
esta prueba. Toda ruta que no esté en RUTAS_PUBLICAS debe responder 401:
  1. sin token
  2. con token vencido
  3. con token manipulado (payload alterado, otra clave, alg=none)
  4. tras 5 minutos de inactividad simulada
  5. sin MFA completado (token_mfa del login, o JWT de sesión que nunca pasó el MFA)
"""

import asyncio
import base64
import re
import uuid

import jwt
import pytest
from fastapi.routing import iter_route_contexts
from sqlalchemy import select

from app.main import app
from app.models import Cliente
from app.seguridad.tokens import ALGORITMO, emitir_token, leer_token
from app.services.sesiones import clave_actividad, crear_sesion
from tests.ayudas import bearer, token_mfa

API = "/api/v1"
INACTIVIDAD_S = 300

# Rutas que NO exigen sesión, y por qué.
RUTAS_PUBLICAS = {
    ("GET", "/health"): "chequeo de vida, sin datos",
    ("GET", "/openapi.json"): "documentación",
    ("GET", "/docs"): "documentación",
    ("GET", "/docs/oauth2-redirect"): "documentación",
    ("GET", "/redoc"): "documentación",
    ("GET", f"{API}/auth/teclado"): "antes del login",
    ("POST", f"{API}/auth/login"): "es el login",
    ("POST", f"{API}/auth/mfa/totp"): "segundo factor: exige token_mfa",
    ("POST", f"{API}/auth/mfa/totp/enrolar"): "segundo factor: exige token_mfa",
    ("POST", f"{API}/auth/biometria/desafio"): "segundo factor (mock hasta B1-08)",
    ("POST", f"{API}/auth/biometria/verificar"): "segundo factor (mock hasta B1-08)",
}


def todas_las_rutas() -> list[tuple[str, str]]:
    """Todas las rutas con su prefijo final (FastAPI ≥ 0.161 anida los routers incluidos)."""
    rutas = []
    for contexto in iter_route_contexts(app.routes):
        metodos = contexto.methods or set()
        rutas.extend((metodo, contexto.path) for metodo in metodos if metodo != "HEAD")
    return sorted(rutas)


RUTAS_DE_DATOS = [r for r in todas_las_rutas() if r not in RUTAS_PUBLICAS]


def url_concreta(ruta: str) -> str:
    return re.sub(r"\{[^}]+\}", str(uuid.uuid4()), ruta)


async def respuestas_401_faltantes(cliente_http, cabeceras: dict) -> list[str]:
    """Rutas de datos que NO respondieron 401 con estas cabeceras."""
    fallas = []
    for metodo, ruta in RUTAS_DE_DATOS:
        respuesta = await cliente_http.request(metodo, url_concreta(ruta), headers=cabeceras)
        bien = (
            respuesta.status_code == 401 and respuesta.headers.get("www-authenticate") == "Bearer"
        )
        if not bien:
            fallas.append(f"{metodo} {ruta} → {respuesta.status_code}")
    return fallas


@pytest.fixture
async def id_carlos(sesion) -> uuid.UUID:
    from scripts.semilla import sembrar

    await sembrar(sesion)
    return await sesion.scalar(select(Cliente.id_cliente).where(Cliente.nombres == "Carlos"))


def alterar_payload(token: str) -> str:
    cabecera, cuerpo, firma = token.split(".")
    datos = base64.urlsafe_b64decode(cuerpo + "==").replace(b'"totp"', b'"xxxx"')
    return f"{cabecera}.{base64.urlsafe_b64encode(datos).decode().rstrip('=')}.{firma}"


def test_la_lista_blanca_solo_tiene_rutas_que_existen():
    assert set(RUTAS_PUBLICAS) <= set(todas_las_rutas())


def test_hay_rutas_de_datos_que_probar():
    """Control: si la lista quedara vacía, todas las pruebas de 401 pasarían sin probar nada."""
    prefijos = ("/cuentas", "/tarjetas", "/transferencias", "/chat", "/asesor", "/admin")
    for prefijo in prefijos:
        assert any(ruta.startswith(f"{API}{prefijo}") for _, ruta in RUTAS_DE_DATOS), prefijo


async def test_con_sesion_valida_ninguna_ruta_de_datos_responde_401(
    cliente_http, sesion, redis_pruebas, id_carlos
):
    """Control: si esto fallara, los 401 de abajo no demostrarían nada."""
    for metodo, ruta in RUTAS_DE_DATOS:
        # Sesión nueva por ruta: logout la revoca y no debe afectar a las siguientes.
        token = (await crear_sesion(sesion, redis_pruebas, id_carlos, "totp")).token
        respuesta = await cliente_http.request(metodo, url_concreta(ruta), headers=bearer(token))
        assert respuesta.status_code != 401, f"{metodo} {ruta}"


async def test_1_sin_token(cliente_http):
    fallas = await respuestas_401_faltantes(cliente_http, {})
    total = len(RUTAS_DE_DATOS)
    porcentaje = 100 * (total - len(fallas)) / total
    print(f"\nRNF-03: {total} rutas de datos, {porcentaje:.1f} % protegidas sin token")  # noqa: T201
    assert fallas == []
    assert await respuestas_401_faltantes(cliente_http, {"Authorization": "Basic YTpi"}) == []


async def test_2_token_vencido(cliente_http, sesion, redis_pruebas, id_carlos):
    """JWT bien firmado y con su sesión activa en Redis y en la base; solo que ya venció."""
    from datetime import UTC, datetime

    from app.models import Sesion

    vencido = emitir_token(id_carlos, "sesion", -1, mfa="totp")
    sesion.add(
        Sesion(
            id_cliente=id_carlos,
            jti=vencido.jti,
            metodo_mfa="totp",
            ultimo_uso=datetime.now(UTC),
            expira_en=vencido.expira_en,
        )
    )
    await sesion.commit()
    await redis_pruebas.set(clave_actividad(vencido.jti), "1", ex=INACTIVIDAD_S)

    assert await respuestas_401_faltantes(cliente_http, bearer(vencido.token)) == []


async def test_3_token_manipulado(cliente_http, sesion, redis_pruebas, id_carlos):
    valido = (await crear_sesion(sesion, redis_pruebas, id_carlos, "totp")).token
    payload = leer_token(valido, "sesion")
    manipulados = {
        "payload_alterado": alterar_payload(valido),
        "firmado_con_otra_clave": jwt.encode(payload, b"x" * 32, algorithm=ALGORITMO),
        "alg_none": jwt.encode(payload, None, algorithm="none"),
        "firma_borrada": valido.rsplit(".", 1)[0] + ".",
        "basura": "esto.no.es-un-jwt",
    }
    for nombre, token in manipulados.items():
        assert await respuestas_401_faltantes(cliente_http, bearer(token)) == [], nombre


async def test_4_tras_5_minutos_de_inactividad(cliente_http, sesion, redis_pruebas, id_carlos):
    token = (await crear_sesion(sesion, redis_pruebas, id_carlos, "totp")).token
    clave = clave_actividad(leer_token(token, "sesion")["jti"])
    assert 0 < await redis_pruebas.ttl(clave) <= INACTIVIDAD_S

    # Simulación: la ventana de 300 s se agota (el JWT de 15 min sigue vigente).
    await redis_pruebas.pexpire(clave, 1)
    await asyncio.sleep(0.05)
    assert leer_token(token, "sesion")  # el JWT por sí solo todavía es válido

    assert await respuestas_401_faltantes(cliente_http, bearer(token)) == []


async def test_5_sin_mfa_completado(cliente_http, sesion, redis_pruebas, id_carlos):
    # a) El token que entrega el login (clave correcta, pero sin segundo factor).
    mfa_pendiente = await token_mfa(cliente_http)
    assert await respuestas_401_faltantes(cliente_http, bearer(mfa_pendiente)) == []

    # b) Un JWT de sesión bien firmado pero que nunca pasó por el MFA (sin sesión registrada).
    sin_mfa = emitir_token(id_carlos, "sesion", 900).token
    await redis_pruebas.set(clave_actividad(leer_token(sin_mfa, "sesion")["jti"]), "1", ex=300)
    assert await respuestas_401_faltantes(cliente_http, bearer(sin_mfa)) == []
