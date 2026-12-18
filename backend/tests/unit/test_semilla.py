import json
from decimal import Decimal
from pathlib import Path

import pytest

from scripts.semilla import (
    CLAVE_PRUEBA,
    CLIENTES,
    MOVIMIENTOS_POR_CLIENTE,
    cargar_clientes_locales,
    cci_de,
    cliente_local,
    digito_luhn,
    generar_movimientos,
    numero_tarjeta,
)

EJEMPLO_LOCAL = Path(__file__).parents[2] / "scripts" / "clientes_locales.example.json"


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


def _local(**cambios) -> dict:
    return {**json.loads(EJEMPLO_LOCAL.read_text(encoding="utf-8"))[0], **cambios}


def test_el_ejemplo_de_clientes_locales_es_valido():
    clientes = cargar_clientes_locales(EJEMPLO_LOCAL)
    assert len(clientes) == 1
    assert clientes[0].saldo_pen == Decimal("2500.00") and clientes[0].clave == "654321"
    assert pasa_luhn(numero_tarjeta(clientes[0].prefijo_tarjeta))


def test_sin_archivo_local_no_hay_clientes_extra(tmp_path):
    assert cargar_clientes_locales(tmp_path / "no_existe.json") == []


def test_cliente_local_sin_clave_usa_la_de_prueba():
    datos = _local()
    del datos["clave"]
    assert cliente_local(datos).clave == CLAVE_PRUEBA


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("documento", "1234"),
        ("prefijo_tarjeta", "4557893333444455"),
        ("cuenta_pen", "19333445566021"),
        ("clave", "12345"),
        ("tipo_documento", "PASAPORTE"),
    ],
)
def test_cliente_local_con_formato_invalido_se_rechaza(campo, valor):
    with pytest.raises(ValueError, match=campo):
        cliente_local(_local(**{campo: valor}))
