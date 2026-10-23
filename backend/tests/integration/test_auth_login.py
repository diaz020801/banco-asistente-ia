"""B1-05: teclado aleatorio, login con Argon2, bloqueo tras 3 intentos y límite por IP."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.models import Cliente, Credencial
from app.seguridad.tokens import leer_token
from scripts.semilla import CLIENTES, numero_tarjeta, sembrar
from tests.ayudas import API, CARLOS, cuerpo_login, login

CLAVE_MALA = "654321"


@pytest.fixture
async def banco(sesion, redis_pruebas):
    await sembrar(sesion)
    return sesion


async def credencial_de_carlos(sesion) -> Credencial:
    sesion.expire_all()
    return await sesion.scalar(
        select(Credencial).join(Cliente).where(Cliente.nombres == CARLOS.nombres)
    )


async def test_teclado_es_aleatorio_y_vence(cliente_http, redis_pruebas):
    respuesta = await cliente_http.get(f"{API}/auth/teclado")
    teclado = respuesta.json()
    assert sorted(teclado["digitos"]) == list(range(10))
    ttl = await redis_pruebas.ttl(f"teclado:{teclado['id_teclado']}")
    assert 0 < ttl <= 120

    ordenes = {tuple((await cliente_http.get(f"{API}/auth/teclado")).json()["digitos"])}
    for _ in range(4):
        ordenes.add(tuple((await cliente_http.get(f"{API}/auth/teclado")).json()["digitos"]))
    assert len(ordenes) > 1


async def test_login_correcto_entrega_token_mfa(banco, cliente_http):
    respuesta = await login(cliente_http)
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["metodos_mfa"] == ["totp"]
    assert datos["requiere_enrolar_totp"] is True
    assert leer_token(datos["token_mfa"], "mfa_pendiente")["tipo"] == "mfa_pendiente"


async def test_el_teclado_sirve_una_sola_vez(banco, cliente_http):
    cuerpo = await cuerpo_login(cliente_http)
    assert (await cliente_http.post(f"{API}/auth/login", json=cuerpo)).status_code == 200
    repetido = await cliente_http.post(f"{API}/auth/login", json=cuerpo)
    assert repetido.status_code == 400


@pytest.mark.parametrize(
    "cambios",
    [
        {"clave": CLAVE_MALA},
        {"documento": "11111111"},
        {"tipo_documento": "CE"},
        {"numero_tarjeta": numero_tarjeta(CLIENTES[1].prefijo_tarjeta)},
    ],
    ids=["clave_mala", "documento_inexistente", "tipo_documento_distinto", "tarjeta_ajena"],
)
async def test_errores_de_login_responden_igual(banco, cliente_http, cambios):
    """No se puede saber si el cliente existe: siempre el mismo 401 y el mismo mensaje."""
    respuesta = await login(cliente_http, **cambios)
    assert respuesta.status_code == 401
    assert respuesta.json()["detail"] == "Documento, tarjeta o clave incorrectos"
    assert respuesta.headers["www-authenticate"] == "Bearer"


async def test_tres_fallos_bloquean_30_minutos(banco, cliente_http):
    assert (await login(cliente_http, CLAVE_MALA)).status_code == 401
    assert (await login(cliente_http, CLAVE_MALA)).status_code == 401
    tercero = await login(cliente_http, CLAVE_MALA)
    assert tercero.status_code == 403

    credencial = await credencial_de_carlos(banco)
    restante = credencial.bloqueado_hasta - datetime.now(UTC)
    assert timedelta(minutes=29) < restante <= timedelta(minutes=30)

    # Bloqueado: ni la clave correcta entra.
    assert (await login(cliente_http)).status_code == 403


async def test_el_bloqueo_vence_y_el_exito_reinicia_el_contador(banco, cliente_http):
    for _ in range(3):
        await login(cliente_http, CLAVE_MALA)
    await banco.execute(
        update(Credencial).values(bloqueado_hasta=datetime.now(UTC) - timedelta(seconds=1))
    )
    await banco.commit()

    assert (await login(cliente_http, CLAVE_MALA)).status_code == 401
    assert (await login(cliente_http)).status_code == 200
    credencial = await credencial_de_carlos(banco)
    assert credencial.intentos_fallidos == 0
    assert credencial.bloqueado_hasta is None


@pytest.mark.parametrize(
    "posiciones", [[1, 2, 3, 4, 5], [1, 2, 3, 4, 5, 6, 7], [0, 1, 2, 3, 4, 10]]
)
async def test_posiciones_invalidas_devuelven_422(banco, cliente_http, posiciones):
    respuesta = await login(cliente_http, posiciones=posiciones)
    assert respuesta.status_code == 422


async def test_mas_de_5_intentos_por_minuto_devuelven_429(banco, cliente_http):
    for _ in range(5):
        assert (await login(cliente_http, documento="11111111")).status_code == 401
    assert (await login(cliente_http, documento="11111111")).status_code == 429
