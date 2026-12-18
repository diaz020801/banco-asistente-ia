"""B1-11: conversaciones reales, acciones pendientes y su confirmación con step-up."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select, update

from app.models import (
    AccionPendiente,
    BitacoraAuditoria,
    Cliente,
    Conversacion,
    Cuenta,
    ModeloIA,
    Tarjeta,
)
from app.services import acciones
from scripts.semilla import CLIENTES
from tests.ayudas import API, codigo_incorrecto, codigo_step_up

CARLOS, ANA = CLIENTES[0], CLIENTES[1]


def eventos_sse(cuerpo: str) -> dict[str, dict]:
    eventos = {}
    for bloque in cuerpo.replace("\r\n", "\n").strip().split("\n\n"):
        campos = dict(linea.split(": ", 1) for linea in bloque.split("\n") if ": " in linea)
        eventos[campos["event"]] = json.loads(campos["data"])
    return eventos


async def nueva_conversacion(cliente_http) -> str:
    respuesta = await cliente_http.post(f"{API}/chat/conversaciones")
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()["id_conversacion"]


async def pedir_bloqueo(cliente_http) -> dict:
    id_conversacion = await nueva_conversacion(cliente_http)
    respuesta = await cliente_http.post(
        f"{API}/chat/conversaciones/{id_conversacion}/mensajes",
        json={"contenido": "bloquea mi tarjeta [TARJETA_1]"},
    )
    return eventos_sse(respuesta.text)


async def confirmar(cliente_http, id_accion, prueba: dict):
    return await cliente_http.post(f"{API}/chat/acciones/{id_accion}/confirmar", json=prueba)


async def tarjeta_de(sesion, nombres: str) -> Tarjeta:
    return await sesion.scalar(
        select(Tarjeta)
        .join(Cuenta)
        .join(Cliente)
        .where(Cliente.nombres == nombres)
        .execution_options(populate_existing=True)
    )


async def accion(sesion, id_accion) -> AccionPendiente:
    return await sesion.scalar(
        select(AccionPendiente)
        .where(AccionPendiente.id_accion == uuid.UUID(str(id_accion)))
        .execution_options(populate_existing=True)
    )


async def test_conversacion_real_con_el_modelo_activo(cliente_con_sesion, sesion):
    respuesta = await cliente_con_sesion.post(f"{API}/chat/conversaciones")
    datos = respuesta.json()
    assert datos["modelo"]["color"] == "azul" and datos["estado"] == "activa"
    fila = await sesion.get(Conversacion, uuid.UUID(datos["id_conversacion"]))
    activo = await sesion.scalar(select(ModeloIA.id_modelo).where(ModeloIA.activo.is_(True)))
    assert fila.id_modelo == activo

    historial = await cliente_con_sesion.get(
        f"{API}/chat/conversaciones/{datos['id_conversacion']}"
    )
    assert historial.status_code == 200 and historial.json()["mensajes"] == []


async def test_sin_modelo_activo_es_503(cliente_con_sesion, sesion):
    await sesion.execute(update(ModeloIA).values(activo=False))
    await sesion.commit()
    assert (await cliente_con_sesion.post(f"{API}/chat/conversaciones")).status_code == 503


async def test_conversacion_de_otro_cliente_es_404(cliente_con_sesion, sesion):
    id_ana = await sesion.scalar(select(Cliente.id_cliente).where(Cliente.nombres == "Ana María"))
    modelo = await sesion.scalar(select(ModeloIA.id_modelo))
    ajena = Conversacion(id_cliente=id_ana, id_modelo=modelo)
    sesion.add(ajena)
    await sesion.commit()
    ruta = f"{API}/chat/conversaciones/{ajena.id_conversacion}"
    assert (await cliente_con_sesion.get(ruta)).status_code == 404
    mensaje = await cliente_con_sesion.post(f"{ruta}/mensajes", json={"contenido": "hola"})
    assert mensaje.status_code == 404


async def test_el_chat_crea_una_accion_pendiente_real(cliente_con_sesion, sesion):
    eventos = await pedir_bloqueo(cliente_con_sesion)
    evento = eventos["accion"]
    tarjeta = await tarjeta_de(sesion, "Carlos")
    assert evento["resumen"] == {"ultimos4": tarjeta.ultimos4, "tipo": "bloqueo_temporal"}

    fila = await accion(sesion, evento["id_accion"])
    assert fila.estado == "pendiente" and fila.tipo == "bloquear_tarjeta"
    assert fila.datos_json == {"id_tarjeta": str(tarjeta.id_tarjeta), "tipo": "bloqueo_temporal"}
    restante = fila.expira_en - datetime.now(UTC)
    assert timedelta(minutes=4) < restante <= timedelta(minutes=5)
    # La IA solo propone: la tarjeta sigue activa hasta que el cliente confirme.
    assert tarjeta.estado == "activa"


async def test_sin_tarjeta_activa_no_crea_accion(cliente_con_sesion, sesion):
    await sesion.execute(update(Tarjeta).values(estado="bloqueada"))
    await sesion.commit()
    eventos = await pedir_bloqueo(cliente_con_sesion)
    assert "accion" not in eventos
    assert await sesion.scalar(select(AccionPendiente)) is None


async def test_confirmar_con_totp_ejecuta_el_bloqueo(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos
):
    id_accion = (await pedir_bloqueo(cliente_con_sesion))["accion"]["id_accion"]
    respuesta = await confirmar(
        cliente_con_sesion, id_accion, await codigo_step_up(redis_pruebas, totp_carlos)
    )
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "confirmada"
    assert respuesta.json()["resultado"]["estado_tarjeta"] == "bloqueo_temporal"
    assert (await tarjeta_de(sesion, "Carlos")).estado == "bloqueo_temporal"
    assert (await accion(sesion, id_accion)).estado == "confirmada"
    bitacora = await sesion.scalar(
        select(BitacoraAuditoria).where(BitacoraAuditoria.accion == "confirmar_accion")
    )
    assert bitacora.trace_id == respuesta.headers["x-trace-id"]

    # Segunda confirmación: 409 (no se ejecuta dos veces).
    otra = await confirmar(
        cliente_con_sesion, id_accion, await codigo_step_up(redis_pruebas, totp_carlos)
    )
    assert otra.status_code == 409


async def test_step_up_incorrecto_no_ejecuta(cliente_con_sesion, sesion, totp_carlos):
    id_accion = (await pedir_bloqueo(cliente_con_sesion))["accion"]["id_accion"]
    malo = {"metodo": "totp", "codigo_totp": codigo_incorrecto(totp_carlos)}
    assert (await confirmar(cliente_con_sesion, id_accion, malo)).status_code == 403
    assert (await accion(sesion, id_accion)).estado == "pendiente"
    assert (await tarjeta_de(sesion, "Carlos")).estado == "activa"


async def test_accion_vencida(cliente_con_sesion, sesion, redis_pruebas, totp_carlos):
    id_accion = (await pedir_bloqueo(cliente_con_sesion))["accion"]["id_accion"]
    await sesion.execute(
        update(AccionPendiente).values(expira_en=datetime.now(UTC) - timedelta(seconds=1))
    )
    await sesion.commit()
    respuesta = await confirmar(
        cliente_con_sesion, id_accion, await codigo_step_up(redis_pruebas, totp_carlos)
    )
    assert respuesta.status_code == 409 and "venció" in respuesta.json()["detail"]
    assert (await accion(sesion, id_accion)).estado == "expirada"
    assert (await tarjeta_de(sesion, "Carlos")).estado == "activa"


async def test_accion_de_otro_cliente_es_404(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos
):
    id_ana = await sesion.scalar(select(Cliente.id_cliente).where(Cliente.nombres == "Ana María"))
    modelo = await sesion.scalar(select(ModeloIA.id_modelo))
    conversacion = Conversacion(id_cliente=id_ana, id_modelo=modelo)
    sesion.add(conversacion)
    await sesion.flush()
    tarjeta_ana = await tarjeta_de(sesion, "Ana María")
    ajena = await acciones.crear_accion_pendiente(
        sesion,
        conversacion.id_conversacion,
        "bloquear_tarjeta",
        {"id_tarjeta": str(tarjeta_ana.id_tarjeta), "tipo": "bloqueada"},
    )
    await sesion.commit()
    for id_accion in (ajena.id_accion, uuid.uuid4()):
        respuesta = await confirmar(
            cliente_con_sesion, id_accion, await codigo_step_up(redis_pruebas, totp_carlos)
        )
        assert respuesta.status_code == 404
    assert (await tarjeta_de(sesion, "Ana María")).estado == "activa"


async def test_si_la_operacion_falla_la_accion_queda_rechazada(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos
):
    id_accion = (await pedir_bloqueo(cliente_con_sesion))["accion"]["id_accion"]
    await sesion.execute(update(Tarjeta).values(estado="bloqueada"))  # alguien la bloqueó antes
    await sesion.commit()
    respuesta = await confirmar(
        cliente_con_sesion, id_accion, await codigo_step_up(redis_pruebas, totp_carlos)
    )
    assert respuesta.status_code == 409
    assert (await accion(sesion, id_accion)).estado == "rechazada"


# ---------- Acción de transferencia (la creará el asistente en la capa 4) ----------


@pytest.fixture
async def accion_transferencia(sesion, cliente_con_sesion, totp_carlos):
    async def crear(monto: str) -> AccionPendiente:
        id_conversacion = uuid.UUID(await nueva_conversacion(cliente_con_sesion))
        origen = await sesion.scalar(
            select(Cuenta).join(Cliente).where(Cliente.nombres == "Carlos", Cuenta.moneda == "PEN")
        )
        destino = await sesion.scalar(
            select(Cuenta)
            .join(Cliente)
            .where(Cliente.nombres == "Ana María", Cuenta.moneda == "PEN")
        )
        nueva = await acciones.crear_accion_pendiente(
            sesion,
            id_conversacion,
            "transferir",
            {
                "id_cuenta_origen": str(origen.id_cuenta),
                "cci_destino": destino.cci,
                "monto": monto,
                "moneda": "PEN",
            },
        )
        await sesion.commit()
        return nueva

    return crear


async def saldo_pen(sesion, nombres: str) -> Decimal:
    return await sesion.scalar(
        select(Cuenta.saldo)
        .join(Cliente)
        .where(Cliente.nombres == nombres, Cuenta.moneda == "PEN")
        .execution_options(populate_existing=True)
    )


async def test_confirmar_transferencia_mueve_el_dinero_una_sola_vez(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos, accion_transferencia
):
    pendiente = await accion_transferencia("120.50")
    respuesta = await confirmar(
        cliente_con_sesion, pendiente.id_accion, await codigo_step_up(redis_pruebas, totp_carlos)
    )
    assert respuesta.status_code == 200, respuesta.text
    resultado = respuesta.json()["resultado"]
    assert resultado["saldo_resultante"] == str(CARLOS.saldo_pen - Decimal("120.50"))
    assert resultado["titular_destino"] == "Ana M*** R*** T***"
    assert await saldo_pen(sesion, "Ana María") == ANA.saldo_pen + Decimal("120.50")

    otra = await confirmar(
        cliente_con_sesion, pendiente.id_accion, await codigo_step_up(redis_pruebas, totp_carlos)
    )
    assert otra.status_code == 409
    assert await saldo_pen(sesion, "Carlos") == CARLOS.saldo_pen - Decimal("120.50")


async def test_transferencia_sin_saldo_queda_rechazada(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos, accion_transferencia
):
    pendiente = await accion_transferencia(str(CARLOS.saldo_pen + 1))
    respuesta = await confirmar(
        cliente_con_sesion, pendiente.id_accion, await codigo_step_up(redis_pruebas, totp_carlos)
    )
    assert respuesta.status_code == 400
    assert (await accion(sesion, pendiente.id_accion)).estado == "rechazada"
    assert await saldo_pen(sesion, "Carlos") == CARLOS.saldo_pen
