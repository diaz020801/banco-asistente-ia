"""B1-09: posición consolidada, movimientos y tarjetas reales, siempre del cliente de la sesión."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select, update

from app.models import Cliente, Cuenta, Movimiento
from app.services import cuentas
from scripts.semilla import CLIENTES, MOVIMIENTOS_POR_CLIENTE, numero_tarjeta
from tests.ayudas import API

CARLOS, ANA = CLIENTES[0], CLIENTES[1]


async def id_de(sesion, nombres: str) -> uuid.UUID:
    return await sesion.scalar(select(Cliente.id_cliente).where(Cliente.nombres == nombres))


async def cuenta_pen_de(sesion, nombres: str) -> Cuenta:
    return await sesion.scalar(
        select(Cuenta).join(Cliente).where(Cliente.nombres == nombres, Cuenta.moneda == "PEN")
    )


async def test_posicion_consolidada_real(cliente_con_sesion):
    respuesta = await cliente_con_sesion.get(f"{API}/cuentas")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["nombres"] == "Carlos"
    assert [c["moneda"] for c in datos["cuentas"]] == ["PEN", "USD"]
    pen, usd = datos["cuentas"]
    assert pen["saldo"] == str(CARLOS.saldo_pen)  # texto exacto, sin float
    assert usd["saldo"] == str(CARLOS.saldo_usd)
    assert pen["numero"] == CARLOS.cuenta_pen and len(pen["cci"]) == 20


async def test_movimientos_del_mas_reciente_al_mas_antiguo(cliente_con_sesion, sesion):
    cuenta = await cuenta_pen_de(sesion, "Carlos")
    ruta = f"{API}/cuentas/{cuenta.id_cuenta}/movimientos"

    todos = (await cliente_con_sesion.get(ruta, params={"limite": 100})).json()
    assert len(todos) == MOVIMIENTOS_POR_CLIENTE
    fechas = [m["fecha"] for m in todos]
    assert fechas == sorted(fechas, reverse=True)
    assert todos[0]["saldo_resultante"] == str(CARLOS.saldo_pen)

    assert len((await cliente_con_sesion.get(ruta)).json()) == 20  # límite por defecto
    assert len((await cliente_con_sesion.get(ruta, params={"limite": 3})).json()) == 3
    assert (await cliente_con_sesion.get(ruta, params={"limite": 101})).status_code == 422


async def test_movimientos_desde_una_fecha(cliente_con_sesion, sesion):
    cuenta = await cuenta_pen_de(sesion, "Carlos")
    desde = datetime.now(UTC) - timedelta(days=3)
    esperados = await sesion.scalar(
        select(func.count())
        .select_from(Movimiento)
        .where(Movimiento.id_cuenta == cuenta.id_cuenta, Movimiento.created_at >= desde)
    )
    assert 0 < esperados < MOVIMIENTOS_POR_CLIENTE
    respuesta = await cliente_con_sesion.get(
        f"{API}/cuentas/{cuenta.id_cuenta}/movimientos",
        params={"desde": desde.isoformat(), "limite": 100},
    )
    assert len(respuesta.json()) == esperados
    assert all(datetime.fromisoformat(m["fecha"]) >= desde for m in respuesta.json())


async def test_cuenta_de_otro_cliente_es_404(cliente_con_sesion, sesion):
    """Carlos no puede ver los movimientos de Ana, y no se le dice que la cuenta existe."""
    cuenta_ana = await cuenta_pen_de(sesion, "Ana María")
    ajena = await cliente_con_sesion.get(f"{API}/cuentas/{cuenta_ana.id_cuenta}/movimientos")
    inexistente = await cliente_con_sesion.get(f"{API}/cuentas/{uuid.uuid4()}/movimientos")
    assert ajena.status_code == inexistente.status_code == 404
    assert ajena.json() == inexistente.json()


async def test_cuenta_desactivada_no_aparece(cliente_con_sesion, sesion):
    await sesion.execute(
        update(Cuenta)
        .where(Cuenta.id_cliente == await id_de(sesion, "Carlos"), Cuenta.moneda == "USD")
        .values(is_active=False)
    )
    await sesion.commit()
    datos = (await cliente_con_sesion.get(f"{API}/cuentas")).json()
    assert [c["moneda"] for c in datos["cuentas"]] == ["PEN"]


async def test_tarjetas_solo_del_cliente(cliente_con_sesion):
    tarjetas = (await cliente_con_sesion.get(f"{API}/tarjetas")).json()
    assert [t["ultimos4"] for t in tarjetas] == [numero_tarjeta(CARLOS.prefijo_tarjeta)[-4:]]
    assert tarjetas[0]["estado"] == "activa"
    assert "pan_hash" not in tarjetas[0]


async def test_servicio_para_el_asistente(sesion, token_sesion):
    """Interfaz de la sección 11 que usará el chat."""
    id_carlos = await id_de(sesion, "Carlos")
    lista = await cuentas.obtener_cuentas(sesion, id_carlos)
    assert sum(c.saldo for c in lista) == CARLOS.saldo_pen + CARLOS.saldo_usd
    assert isinstance(lista[0].saldo, Decimal)
