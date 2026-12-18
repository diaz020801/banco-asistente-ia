"""B1-07: sesión con JWT, usuario_actual, inactividad de 5 minutos en Redis y logout."""

from sqlalchemy import select, update

from app.models import Cliente, Sesion
from app.seguridad.tokens import leer_token
from tests.ayudas import API, bearer, iniciar_sesion_completa

CUENTAS = f"{API}/cuentas"


def clave_actividad(token: str) -> str:
    return f"actividad:{leer_token(token, 'sesion')['jti']}"


async def test_flujo_real_hasta_los_datos(sesion, cliente_http):
    """Teclado → login → enrolar → TOTP → datos → logout → 401, todo por la API."""
    from scripts.semilla import sembrar

    await sembrar(sesion)
    token = await iniciar_sesion_completa(cliente_http)
    assert (await cliente_http.get(CUENTAS, headers=bearer(token))).status_code == 200

    assert (await cliente_http.post(f"{API}/auth/logout", headers=bearer(token))).status_code == 204
    despues = await cliente_http.get(CUENTAS, headers=bearer(token))
    assert despues.status_code == 401
    assert despues.headers["www-authenticate"] == "Bearer"


async def test_cada_peticion_renueva_los_5_minutos(cliente_http, token_sesion, redis_pruebas):
    clave = clave_actividad(token_sesion)
    await redis_pruebas.expire(clave, 10)  # como si hubieran pasado 4 min 50 s sin actividad
    assert (await cliente_http.get(CUENTAS, headers=bearer(token_sesion))).status_code == 200
    assert 295 <= await redis_pruebas.ttl(clave) <= 300


async def test_sin_actividad_la_sesion_muere_aunque_el_jwt_siga_vigente(
    cliente_http, token_sesion, redis_pruebas
):
    await redis_pruebas.delete(clave_actividad(token_sesion))
    respuesta = await cliente_http.get(CUENTAS, headers=bearer(token_sesion))
    assert respuesta.status_code == 401
    assert respuesta.json()["detail"] == "Sesión cerrada por inactividad"


async def test_logout_marca_la_sesion_como_revocada(sesion, cliente_http, token_sesion):
    assert (
        await cliente_http.post(f"{API}/auth/logout", headers=bearer(token_sesion))
    ).status_code == 204
    jti = leer_token(token_sesion, "sesion")["jti"]
    sesion.expire_all()
    assert (await sesion.scalar(select(Sesion).where(Sesion.jti == jti))).revocada is True


async def test_sesion_revocada_en_la_base_no_entra(sesion, cliente_http, token_sesion):
    """Aunque Redis aún tenga la actividad, la base manda."""
    await sesion.execute(update(Sesion).values(revocada=True))
    await sesion.commit()
    assert (await cliente_http.get(CUENTAS, headers=bearer(token_sesion))).status_code == 401


async def test_cliente_desactivado_no_entra(sesion, cliente_http, token_sesion):
    await sesion.execute(update(Cliente).values(is_active=False))
    await sesion.commit()
    assert (await cliente_http.get(CUENTAS, headers=bearer(token_sesion))).status_code == 401


async def test_revocar_sin_sesiones_activas_no_falla(sesion, redis_pruebas):
    import uuid

    from app.services.sesiones import revocar_sesiones_del_cliente

    await revocar_sesiones_del_cliente(sesion, redis_pruebas, uuid.uuid4())


async def test_logout_sin_sesion_devuelve_401(cliente_http):
    assert (await cliente_http.post(f"{API}/auth/logout")).status_code == 401
