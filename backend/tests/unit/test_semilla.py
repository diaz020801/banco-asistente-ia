from decimal import Decimal

import pytest

from scripts.semilla import (
    CLIENTES,
    MOVIMIENTOS_POR_CLIENTE,
    cci_de,
    digito_luhn,
    generar_movimientos,
    numero_tarjeta,
)


def pasa_luhn(numero: str) -> bool:
    return digito_luhn(numero[:-1]) == numero[-1]


def test_luhn_con_numero_conocido():
    assert pasa_luhn("4111111111111111")
    assert not pasa_luhn("4111111111111112")


@pytest.mark.parametrize("cliente", CLIENTES, ids=lambda c: c.nombres)
def test_datos_de_cada_cliente(cliente):
    pan = numero_tarjeta(cliente.prefijo_tarjeta)
    assert len(pan) == 16 and pasa_luhn(pan)
    for numero in (cliente.cuenta_pen, cliente.cuenta_usd):
        cci = cci_de(numero)
        assert len(cci) == 20 and cci.isdigit()


def test_los_cci_no_se_repiten():
    ccis = [cci_de(n) for c in CLIENTES for n in (c.cuenta_pen, c.cuenta_usd)]
    assert len(set(ccis)) == len(ccis)


@pytest.mark.parametrize("saldo_final", [Decimal("4850.75"), Decimal("120.00")])
def test_movimientos_cuadran_con_el_saldo(saldo_final):
    movimientos = generar_movimientos(saldo_final, semilla=1)
    assert len(movimientos) == MOVIMIENTOS_POR_CLIENTE
    assert movimientos[0]["saldo_resultante"] == saldo_final
    # Del más reciente al más antiguo: el saldo anterior se deduce del movimiento.
    for actual, anterior in zip(movimientos, movimientos[1:], strict=False):
        signo = 1 if actual["tipo"] == "abono" else -1
        assert anterior["saldo_resultante"] == actual["saldo_resultante"] - signo * actual["monto"]
    assert all(m["monto"] > 0 and m["saldo_resultante"] >= 0 for m in movimientos)
