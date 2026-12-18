"""B1-08: huella del dispositivo para el login y el step-up, con desafío ligado a la operación."""

import base64
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select, update

from app.models import (
    AccionPendiente,
    Cliente,
    Cuenta,
    DesafioBiometrico,
    Dispositivo,
    Tarjeta,
)
from app.seguridad.biometria import firmar
from app.seguridad.cifrado import descifrar
from app.seguridad.tokens import leer_token
from tests.ayudas import API, bearer, codigo_step_up, login

RUTA_DESAFIO = f"{API}/auth/biometria/desafio"
RUTA_VERIFICAR = f"{API}/auth/biometria/verificar"


@pytest.fixture
async def dispositivo_carlos(cliente_con_sesion, redis_pruebas, totp_carlos) -> tuple[str, bytes]:
    """Registra el celular de Carlos como lo haría la app. Devuelve (id_dispositivo, clave)."""
    respuesta = await cliente_con_sesion.post(
        f"{API}/auth/dispositivos",
        json={
            "nombre": "Galaxy A54",
            "codigo_totp": (await codigo_step_up(redis_pruebas, totp_carlos))["codigo_totp"],
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    datos = respuesta.json()
    return datos["id_dispositivo"], base64.b64decode(datos["clave_dispositivo_b64"])


async def desafio(cliente_http, id_dispositivo: str, operacion: dict | None = None, **headers):
    cuerpo = {"id_dispositivo": id_dispositivo} | ({"operacion": operacion} if operacion else {})
    return await cliente_http.post(RUTA_DESAFIO, json=cuerpo, headers=headers or None)


async def prueba_huella(cliente_http, dispositivo, operacion: dict) -> dict:
    """Pide el desafío para la operación y lo firma con la clave del celular (la 'huella')."""
    id_dispositivo, clave = dispositivo
    respuesta = await desafio(cliente_http, id_dispositivo, operacion)
    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()
    return {
        "metodo": "biometria",
        "id_desafio": datos["id_desafio"],
        "firma": firmar(clave, datos["valor"]),
    }


async def token_mfa_de_carlos(cliente_http) -> str:
    respuesta = await login(cliente_http)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["token_mfa"]


async def tarjeta_carlos(sesion) -> Tarjeta:
    return await sesion.scalar(
        select(Tarjeta)
        .join(Cuenta)
        .join(Cliente)
        .where(Cliente.nombres == "Carlos")
        .execution_options(populate_existing=True)
    )


# ---------- Registro del dispositivo ----------


async def test_registro_exige_totp_valido(cliente_con_sesion, totp_carlos):
    respuesta = await cliente_con_sesion.post(
        f"{API}/auth/dispositivos", json={"nombre": "Celular", "codigo_totp": "000000"}
    )
    assert respuesta.status_code == 403


async def test_la_clave_se_entrega_una_vez_y_se_guarda_cifrada(sesion, dispositivo_carlos):
    id_dispositivo, clave = dispositivo_carlos
    assert len(clave) == 32
    fila = await sesion.get(Dispositivo, uuid.UUID(id_dispositivo))
    clave_b64 = base64.b64encode(clave)
    assert clave_b64 not in fila.clave_dispositivo_cifrada
    assert descifrar(fila.clave_dispositivo_cifrada) == clave_b64.decode()


# ---------- Login con huella ----------


async def test_login_completo_con_huella(cliente_http, sesion, redis_pruebas, dispositivo_carlos):
    cliente_http.headers.pop("Authorization", None)
    respuesta = await login(cliente_http)
    assert respuesta.json()["metodos_mfa"] == ["totp", "biometria"]
    token_mfa = respuesta.json()["token_mfa"]

    id_dispositivo, clave = dispositivo_carlos
    reto = (await desafio(cliente_http, id_dispositivo, **bearer(token_mfa))).json()
    acceso = await cliente_http.post(
        RUTA_VERIFICAR,
        json={"id_desafio": reto["id_desafio"], "firma": firmar(clave, reto["valor"])},
        headers=bearer(token_mfa),
    )
    assert acceso.status_code == 200, acceso.text
    token = acceso.json()["access_token"]
    assert leer_token(token, "sesion")["mfa"] == "biometria"
    assert (await cliente_http.get(f"{API}/cuentas", headers=bearer(token))).status_code == 200

    # El desafío quedó usado y el dispositivo registra su último uso.
    fila = await sesion.get(DesafioBiometrico, uuid.UUID(reto["id_desafio"]))
    await sesion.refresh(fila)
    assert fila.usado is True and fila.proposito == "login"
    dispositivo = await sesion.get(Dispositivo, uuid.UUID(id_dispositivo))
    await sesion.refresh(dispositivo)
    assert dispositivo.ultimo_uso is not None


async def _verificar_login(cliente_http, token_mfa, id_desafio, firma):
    return await cliente_http.post(
        RUTA_VERIFICAR, json={"id_desafio": id_desafio, "firma": firma}, headers=bearer(token_mfa)
    )


async def test_un_desafio_sirve_una_sola_vez(cliente_http, dispositivo_carlos):
    cliente_http.headers.pop("Authorization", None)
    id_dispositivo, clave = dispositivo_carlos
    token_mfa = await token_mfa_de_carlos(cliente_http)
    reto = (await desafio(cliente_http, id_dispositivo, **bearer(token_mfa))).json()
    firma = firmar(clave, reto["valor"])
    assert (
        await _verificar_login(cliente_http, token_mfa, reto["id_desafio"], firma)
    ).status_code == 200

    otro_token = await token_mfa_de_carlos(cliente_http)
    repetido = await _verificar_login(cliente_http, otro_token, reto["id_desafio"], firma)
    assert repetido.status_code == 401


async def test_desafio_vencido(cliente_http, sesion, dispositivo_carlos):
    cliente_http.headers.pop("Authorization", None)
    id_dispositivo, clave = dispositivo_carlos
    token_mfa = await token_mfa_de_carlos(cliente_http)
    reto = (await desafio(cliente_http, id_dispositivo, **bearer(token_mfa))).json()
    await sesion.execute(
        update(DesafioBiometrico).values(expira_en=datetime.now(UTC) - timedelta(seconds=1))
    )
    await sesion.commit()
    firma = firmar(clave, reto["valor"])
    assert (
        await _verificar_login(cliente_http, token_mfa, reto["id_desafio"], firma)
    ).status_code == 401


async def test_tres_firmas_malas_bloquean(cliente_http, dispositivo_carlos):
    cliente_http.headers.pop("Authorization", None)
    id_dispositivo, _ = dispositivo_carlos
    token_mfa = await token_mfa_de_carlos(cliente_http)
    estados = []
    for _ in range(3):
        reto = (await desafio(cliente_http, id_dispositivo, **bearer(token_mfa))).json()
        firma_falsa = firmar(b"x" * 32, reto["valor"])  # sin la clave real (sin huella)
        estados.append(
            (
                await _verificar_login(cliente_http, token_mfa, reto["id_desafio"], firma_falsa)
            ).status_code
        )
    assert estados == [401, 401, 403]


async def test_desafio_de_dispositivo_ajeno_es_404(cliente_http, sesion, dispositivo_carlos):
    cliente_http.headers.pop("Authorization", None)
    id_ana = await sesion.scalar(select(Cliente.id_cliente).where(Cliente.nombres == "Ana María"))
    ajeno = Dispositivo(id_cliente=id_ana, nombre="Celular de Ana", clave_dispositivo_cifrada=b"x")
    sesion.add(ajeno)
    await sesion.commit()
    token_mfa = await token_mfa_de_carlos(cliente_http)
    respuesta = await desafio(cliente_http, str(ajeno.id_dispositivo), **bearer(token_mfa))
    assert respuesta.status_code == 404


async def test_cada_desafio_exige_su_tipo_de_token(cliente_con_sesion, dispositivo_carlos):
    id_dispositivo, _ = dispositivo_carlos
    sesion_token = cliente_con_sesion.headers["Authorization"]
    # Desafío de login con token de sesión (no es token_mfa): 401.
    assert (await desafio(cliente_con_sesion, id_dispositivo)).status_code == 401
    # Desafío de step-up sin token: 401.
    cliente_con_sesion.headers.pop("Authorization")
    operacion = {"tipo": "accion", "id_accion": str(uuid.uuid4())}
    assert (await desafio(cliente_con_sesion, id_dispositivo, operacion)).status_code == 401
    cliente_con_sesion.headers["Authorization"] = sesion_token


# ---------- Step-up con huella ligado a la operación ----------


async def test_bloqueo_con_huella(cliente_con_sesion, sesion, dispositivo_carlos):
    tarjeta = await tarjeta_carlos(sesion)
    operacion = {"tipo": "bloqueo", "id_tarjeta": str(tarjeta.id_tarjeta), "estado": "bloqueada"}
    prueba = await prueba_huella(cliente_con_sesion, dispositivo_carlos, operacion)
    respuesta = await cliente_con_sesion.post(
        f"{API}/tarjetas/{tarjeta.id_tarjeta}/bloqueo",
        json={"tipo": "bloqueada", "step_up": prueba},
    )
    assert respuesta.status_code == 200
    assert (await tarjeta_carlos(sesion)).estado == "bloqueada"


async def test_firma_de_otra_operacion_no_sirve(cliente_con_sesion, sesion, dispositivo_carlos):
    """Se firmó un bloqueo TEMPORAL; no sirve para el bloqueo definitivo ni para el login."""
    tarjeta = await tarjeta_carlos(sesion)
    operacion = {
        "tipo": "bloqueo",
        "id_tarjeta": str(tarjeta.id_tarjeta),
        "estado": "bloqueo_temporal",
    }
    prueba = await prueba_huella(cliente_con_sesion, dispositivo_carlos, operacion)
    respuesta = await cliente_con_sesion.post(
        f"{API}/tarjetas/{tarjeta.id_tarjeta}/bloqueo",
        json={"tipo": "bloqueada", "step_up": prueba},
    )
    assert respuesta.status_code == 403
    assert (await tarjeta_carlos(sesion)).estado == "activa"


async def test_transferencia_con_huella_ligada_al_monto(
    cliente_con_sesion, sesion, dispositivo_carlos
):
    origen = await sesion.scalar(
        select(Cuenta).join(Cliente).where(Cliente.nombres == "Carlos", Cuenta.moneda == "PEN")
    )
    destino = await sesion.scalar(
        select(Cuenta).join(Cliente).where(Cliente.nombres == "Ana María", Cuenta.moneda == "PEN")
    )
    saldo_inicial = origen.saldo
    datos = {
        "id_cuenta_origen": str(origen.id_cuenta),
        "cci_destino": destino.cci,
        "monto": "10.00",
        "moneda": "PEN",
    }
    prueba = await prueba_huella(
        cliente_con_sesion, dispositivo_carlos, {"tipo": "transferencia", **datos}
    )

    # Alguien cambia el monto antes de enviar: la firma era para S/ 10, no para S/ 1000.
    alterada = await cliente_con_sesion.post(
        f"{API}/transferencias",
        json=datos | {"monto": "1000.00", "step_up": prueba},
        headers={"X-Idempotency-Key": str(uuid.uuid4())},
    )
    assert alterada.status_code == 403

    prueba = await prueba_huella(
        cliente_con_sesion, dispositivo_carlos, {"tipo": "transferencia", **datos}
    )
    correcta = await cliente_con_sesion.post(
        f"{API}/transferencias",
        json=datos | {"monto": "10", "step_up": prueba},  # "10" = "10.00"
        headers={"X-Idempotency-Key": str(uuid.uuid4())},
    )
    assert correcta.status_code == 201, correcta.text
    nuevo = await sesion.scalar(
        select(Cuenta.saldo)
        .where(Cuenta.id_cuenta == origen.id_cuenta)
        .execution_options(populate_existing=True)
    )
    assert nuevo == saldo_inicial - Decimal("10.00")


async def test_accion_del_chat_confirmada_con_huella(
    cliente_con_sesion, sesion, dispositivo_carlos
):
    conversacion = (await cliente_con_sesion.post(f"{API}/chat/conversaciones")).json()
    await cliente_con_sesion.post(
        f"{API}/chat/conversaciones/{conversacion['id_conversacion']}/mensajes",
        json={"contenido": "bloquea mi tarjeta"},
    )
    id_accion = await sesion.scalar(select(AccionPendiente.id_accion))
    prueba = await prueba_huella(
        cliente_con_sesion, dispositivo_carlos, {"tipo": "accion", "id_accion": str(id_accion)}
    )
    respuesta = await cliente_con_sesion.post(
        f"{API}/chat/acciones/{id_accion}/confirmar", json=prueba
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "confirmada"
