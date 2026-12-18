import uuid
from decimal import Decimal

from app.seguridad import biometria

ORIGEN = uuid.uuid4()


def transferencia(**cambios) -> str:
    datos = {
        "id_cuenta_origen": ORIGEN,
        "cci_destino": "0" * 20,
        "cuenta_destino": None,
        "monto": Decimal("10.00"),
        "moneda": "PEN",
    } | cambios
    return biometria.proposito_transferencia(**datos)


def test_firma_valida_solo_con_la_clave_y_el_valor_correctos():
    clave, valor = biometria.generar_clave_dispositivo(), biometria.generar_valor()
    firma = biometria.firmar(clave, valor)
    assert len(firma) == 64
    assert biometria.firma_valida(clave, valor, firma)
    assert not biometria.firma_valida(biometria.generar_clave_dispositivo(), valor, firma)
    assert not biometria.firma_valida(clave, biometria.generar_valor(), firma)
    assert not biometria.firma_valida(clave, valor, "0" * 64)


def test_claves_y_valores_aleatorios():
    assert len(biometria.generar_clave_dispositivo()) == 32
    primero, segundo = biometria.generar_valor(), biometria.generar_valor()
    assert primero != segundo
    assert len(biometria.generar_valor()) == 64


def test_proposito_de_transferencia_cambia_con_cualquier_dato():
    base = transferencia()
    assert base.startswith("transferencia:") and len(base) <= 100
    assert transferencia(monto=Decimal("10")) == base  # mismo monto escrito distinto
    for cambio in (
        {"monto": Decimal("10.01")},
        {"cci_destino": "1" * 20},
        {"moneda": "USD"},
        {"id_cuenta_origen": uuid.uuid4()},
        {"cci_destino": None, "cuenta_destino": "193-12345678-0-12"},
    ):
        assert transferencia(**cambio) != base, cambio


def test_propositos_de_accion_y_bloqueo():
    id_ = uuid.uuid4()
    assert biometria.proposito_accion(id_) == f"accion:{id_}"
    assert biometria.proposito_bloqueo(id_, "bloqueada") != biometria.proposito_bloqueo(
        id_, "bloqueo_temporal"
    )
