from decimal import Decimal

import pytest

from app.services.ia.borrador import completa, monto_suelto
from app.services.ia.clasificador import por_reglas


@pytest.mark.parametrize(
    ("texto", "monto"),
    [
        ("500", "500.00"),
        ("500 y su cci es :", "500.00"),
        ("1,500.50 por favor", "1500.50"),
        ("[CCI_1]", None),  # el número del marcador no es un monto
        ("a [CUENTA_2]", None),
        ("listo", None),
    ],
)
def test_monto_suelto(texto, monto):
    assert monto_suelto(texto) == (Decimal(monto) if monto else None)


@pytest.mark.parametrize(
    ("texto", "sigue"),
    [
        ("500", True),
        ("[CCI_1]", True),
        ("es la [CUENTA_1]", True),
        ("100 soles a [CCI_1]", True),
        ("¿cuánto tengo?", False),  # otro pedido: la transferencia se deja
        ("bloquea mi tarjeta", False),
        ("gracias", False),
    ],
)
def test_completa(texto, sigue):
    assert completa(por_reglas(texto), texto) is sigue
