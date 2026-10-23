"""B1-10: transferencias con idempotencia, step-up, FOR UPDATE y concurrencia."""

import asyncio
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.models import BitacoraAuditoria, Cliente, Cuenta, Movimiento, Transferencia
from app.schemas.transferencias import TransferenciaCrear
from app.services import transferencias
from app.services.errores import ConflictoError, SolicitudInvalidaError
from scripts.semilla import CLIENTES
from tests.ayudas import API, codigo_incorrecto, codigo_step_up

CARLOS, ANA = CLIENTES[0], CLIENTES[1]
RUTA = f"{API}/transferencias"


async def cuenta(sesion, nombres: str, moneda: str = "PEN") -> Cuenta:
    return await sesion.scalar(
        select(Cuenta)
        .join(Cliente)
        .where(Cliente.nombres == nombres, Cuenta.moneda == moneda)
        .execution_options(populate_existing=True)  # datos frescos sin expirar otros objetos
    )


async def total_del_banco(sesion, moneda: str = "PEN") -> Decimal:
    return await sesion.scalar(select(func.sum(Cuenta.saldo)).where(Cuenta.moneda == moneda))


def cuerpo(origen: Cuenta, destino_cci: str, monto: str, step_up: dict, **cambios) -> dict:
    return {
        "id_cuenta_origen": str(origen.id_cuenta),
        "cci_destino": destino_cci,
        "monto": monto,
        "moneda": "PEN",
        "step_up": step_up,
    } | cambios


def clave() -> dict:
    return {"X-Idempotency-Key": str(uuid.uuid4())}


@pytest.fixture
async def cuentas_pen(sesion, totp_carlos) -> tuple[Cuenta, Cuenta]:
    return await cuenta(sesion, "Carlos"), await cuenta(sesion, "Ana María")


async def test_transferencia_exitosa(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos, cuentas_pen
):
    carlos, ana = cuentas_pen
    total_antes = await total_del_banco(sesion)
    step_up = await codigo_step_up(redis_pruebas, totp_carlos)

    respuesta = await cliente_con_sesion.post(
        RUTA, json=cuerpo(carlos, ana.cci, "250.25", step_up), headers=clave()
    )
    assert respuesta.status_code == 201, respuesta.text
    datos = respuesta.json()
    assert datos["estado"] == "completada"
    assert datos["titular_destino"] == "Ana M*** R*** T***"
    assert datos["saldo_resultante"] == str(CARLOS.saldo_pen - Decimal("250.25"))

    assert (await cuenta(sesion, "Carlos")).saldo == CARLOS.saldo_pen - Decimal("250.25")
    assert (await cuenta(sesion, "Ana María")).saldo == ANA.saldo_pen + Decimal("250.25")
    assert await total_del_banco(sesion) == total_antes

    movimientos = (
        await sesion.scalars(
            select(Movimiento)
            .where(Movimiento.monto == Decimal("250.25"))
            .order_by(Movimiento.tipo)
        )
    ).all()
    assert [(m.tipo, m.saldo_resultante) for m in movimientos] == [
        ("abono", ANA.saldo_pen + Decimal("250.25")),
        ("cargo", CARLOS.saldo_pen - Decimal("250.25")),
    ]
    bitacora = await sesion.scalar(
        select(BitacoraAuditoria).where(
            BitacoraAuditoria.trace_id == respuesta.headers["x-trace-id"]
        )
    )
    assert bitacora.accion == "transferir" and ana.cci not in str(bitacora.detalle_json)


async def test_transferencia_por_numero_de_cuenta(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos, cuentas_pen
):
    carlos, ana = cuentas_pen
    datos = cuerpo(
        carlos, None, "10.00", await codigo_step_up(redis_pruebas, totp_carlos),
        cuenta_destino=ana.numero,
    )  # fmt: skip
    respuesta = await cliente_con_sesion.post(RUTA, json=datos, headers=clave())
    assert respuesta.status_code == 201


async def test_clave_repetida_es_409_con_el_id_original(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos, cuentas_pen
):
    carlos, ana = cuentas_pen
    cabecera = clave()
    primera = await cliente_con_sesion.post(
        RUTA,
        json=cuerpo(carlos, ana.cci, "100.00", await codigo_step_up(redis_pruebas, totp_carlos)),
        headers=cabecera,
    )
    # El reintento llega con un código ya usado: igual responde 409, sin gastar step-up.
    repetida = await cliente_con_sesion.post(
        RUTA,
        json=cuerpo(carlos, ana.cci, "100.00", {"metodo": "totp", "codigo_totp": "000000"}),
        headers=cabecera,
    )
    assert repetida.status_code == 409
    assert repetida.json()["id_transferencia"] == primera.json()["id_transferencia"]
    assert (await cuenta(sesion, "Carlos")).saldo == CARLOS.saldo_pen - Decimal("100.00")


@pytest.mark.parametrize(
    ("caso", "estado", "mensaje"),
    [
        ("saldo_insuficiente", 400, "Saldo insuficiente"),
        ("misma_cuenta", 400, "son la misma"),
        ("otra_moneda", 400, "misma moneda"),
        ("destino_inexistente", 404, "destino"),
        ("origen_ajeno", 404, "Cuenta no encontrada"),
    ],
)
async def test_transferencias_rechazadas_no_mueven_dinero(
    cliente_con_sesion, sesion, redis_pruebas, totp_carlos, cuentas_pen, caso, estado, mensaje
):
    carlos, ana = cuentas_pen
    carlos_usd = await cuenta(sesion, "Carlos", "USD")
    datos = {
        "saldo_insuficiente": {"monto": str(CARLOS.saldo_pen + Decimal("0.01"))},
        "misma_cuenta": {"cci_destino": carlos.cci},
        "otra_moneda": {"cci_destino": carlos_usd.cci},
        "destino_inexistente": {"cci_destino": "9" * 20},
        "origen_ajeno": {"id_cuenta_origen": str(ana.id_cuenta)},
    }[caso]
    total_antes = await total_del_banco(sesion)
    step_up = await codigo_step_up(redis_pruebas, totp_carlos)

    respuesta = await cliente_con_sesion.post(
        RUTA, json=cuerpo(carlos, ana.cci, "50.00", step_up) | datos, headers=clave()
    )
    assert respuesta.status_code == estado
    assert mensaje in respuesta.json()["detail"]
    assert await total_del_banco(sesion) == total_antes
    assert (await cuenta(sesion, "Carlos")).saldo == CARLOS.saldo_pen
    assert await sesion.scalar(select(func.count()).select_from(Transferencia)) == 0


async def test_step_up_incorrecto_es_403_y_no_mueve_dinero(
    cliente_con_sesion, sesion, totp_carlos, cuentas_pen
):
    carlos, ana = cuentas_pen
    malo = {"metodo": "totp", "codigo_totp": codigo_incorrecto(totp_carlos)}
    respuesta = await cliente_con_sesion.post(
        RUTA, json=cuerpo(carlos, ana.cci, "50.00", malo), headers=clave()
    )
    assert respuesta.status_code == 403
    assert (await cuenta(sesion, "Carlos")).saldo == CARLOS.saldo_pen


async def test_sin_clave_de_idempotencia_es_422(cliente_con_sesion, totp_carlos, cuentas_pen):
    carlos, ana = cuentas_pen
    datos = cuerpo(carlos, ana.cci, "50.00", {"metodo": "totp", "codigo_totp": "123456"})
    assert (await cliente_con_sesion.post(RUTA, json=datos)).status_code == 422


async def test_titular_oculto(cliente_con_sesion, cuentas_pen):
    _, ana = cuentas_pen
    titular = f"{API}/transferencias/titular"
    respuesta = await cliente_con_sesion.get(titular, params={"cci": ana.cci})
    assert respuesta.json() == {"cci": ana.cci, "titular": "Ana M*** R*** T***"}
    assert (await cliente_con_sesion.get(titular, params={"cci": "9" * 20})).status_code == 404
    assert (await cliente_con_sesion.get(titular, params={"cci": "123"})).status_code == 422


def test_la_clave_de_idempotencia_depende_del_cliente():
    a, b = uuid.uuid4(), uuid.uuid4()
    assert transferencias.hash_idempotencia(a, "clave-1") != transferencias.hash_idempotencia(
        b, "clave-1"
    )


# ---------- Concurrencia (contra la base real, sin pasar por HTTP ni step-up) ----------


async def _transferir_en_su_sesion(motor, id_cliente, datos, clave_idem):
    async with async_sessionmaker(motor, expire_on_commit=False)() as sesion:
        try:
            await transferencias.transferir(sesion, id_cliente, datos, clave_idem)
            await sesion.commit()
            return "ok"
        except (SolicitudInvalidaError, ConflictoError) as error:
            await sesion.rollback()
            return type(error).__name__


def _datos(origen: Cuenta, destino: Cuenta, monto: str) -> TransferenciaCrear:
    return TransferenciaCrear(
        id_cuenta_origen=origen.id_cuenta,
        cci_destino=destino.cci,
        monto=Decimal(monto),
        moneda="PEN",
        step_up={"metodo": "totp", "codigo_totp": "000000"},
    )


async def test_20_transferencias_simultaneas_nunca_dejan_saldo_negativo(
    motor_pruebas, sesion, cuentas_pen
):
    carlos, ana = cuentas_pen
    total_antes = await total_del_banco(sesion)
    monto = Decimal("300.00")  # 20 x 300 = 6000 > 4850.75: solo alcanza para 16

    resultados = await asyncio.gather(
        *(
            _transferir_en_su_sesion(
                motor_pruebas, carlos.id_cliente, _datos(carlos, ana, str(monto)), f"conc-{i}"
            )
            for i in range(20)
        )
    )
    exitosas = resultados.count("ok")
    assert exitosas == int(CARLOS.saldo_pen // monto) == 16
    assert resultados.count("SolicitudInvalidaError") == 4
    assert (await cuenta(sesion, "Carlos")).saldo == CARLOS.saldo_pen - exitosas * monto
    assert await total_del_banco(sesion) == total_antes  # el dinero no se crea ni se pierde


async def test_transferencias_cruzadas_no_se_bloquean(motor_pruebas, sesion, cuentas_pen):
    """A→B y B→A al mismo tiempo: el orden fijo de los FOR UPDATE evita el deadlock."""
    carlos, ana = cuentas_pen
    total_antes = await total_del_banco(sesion)
    tareas = []
    for i in range(10):
        tareas.append(
            _transferir_en_su_sesion(
                motor_pruebas, carlos.id_cliente, _datos(carlos, ana, "1.00"), f"ida-{i}"
            )
        )
        tareas.append(
            _transferir_en_su_sesion(
                motor_pruebas, ana.id_cliente, _datos(ana, carlos, "1.00"), f"vuelta-{i}"
            )
        )
    assert await asyncio.wait_for(asyncio.gather(*tareas), timeout=30) == ["ok"] * 20
    assert (await cuenta(sesion, "Carlos")).saldo == CARLOS.saldo_pen
    assert await total_del_banco(sesion) == total_antes


async def test_misma_clave_al_mismo_tiempo_crea_una_sola_transferencia(
    motor_pruebas, sesion, cuentas_pen
):
    carlos, ana = cuentas_pen
    resultados = await asyncio.gather(
        *(
            _transferir_en_su_sesion(
                motor_pruebas, carlos.id_cliente, _datos(carlos, ana, "10.00"), "misma-clave"
            )
            for _ in range(5)
        )
    )
    assert sorted(resultados) == ["ConflictoError"] * 4 + ["ok"]
    assert await sesion.scalar(select(func.count()).select_from(Transferencia)) == 1
    assert (await cuenta(sesion, "Carlos")).saldo == CARLOS.saldo_pen - Decimal("10.00")
