import uuid
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.auth import LoginCrear
from app.schemas.comunes import PruebaMFA
from app.schemas.transferencias import TransferenciaCrear

TOTP = {"metodo": "totp", "codigo_totp": "123456"}


def transferencia(**cambios) -> TransferenciaCrear:
    datos = {
        "id_cuenta_origen": str(uuid.uuid4()),
        "cci_destino": "0" * 20,
        "monto": "100.50",
        "moneda": "PEN",
        "step_up": TOTP,
    } | cambios
    return TransferenciaCrear.model_validate(datos)


def test_prueba_mfa_totp_requiere_codigo():
    with pytest.raises(ValidationError):
        PruebaMFA(metodo="totp")


def test_prueba_mfa_biometria_requiere_desafio_y_firma():
    with pytest.raises(ValidationError):
        PruebaMFA(metodo="biometria", id_desafio=uuid.uuid4())
    prueba = PruebaMFA(metodo="biometria", id_desafio=uuid.uuid4(), firma="a" * 64)
    assert prueba.metodo == "biometria"


def test_transferencia_valida_conserva_el_monto_exacto():
    assert transferencia().monto == Decimal("100.50")


@pytest.mark.parametrize("monto", ["0", "-5", "10.123", "123456789012345.00"])
def test_transferencia_rechaza_montos_invalidos(monto):
    with pytest.raises(ValidationError):
        transferencia(monto=monto)


def test_transferencia_exige_exactamente_un_destino():
    with pytest.raises(ValidationError):
        transferencia(cuenta_destino="193-12345678-0-12")
    with pytest.raises(ValidationError):
        transferencia(cci_destino=None)
    assert transferencia(cci_destino=None, cuenta_destino="193-12345678-0-12")


def test_entrada_rechaza_campos_desconocidos():
    """El cliente no decide lo que decide el servidor (por ejemplo, el estado)."""
    with pytest.raises(ValidationError):
        transferencia(estado="completada")


@pytest.mark.parametrize("clave", ["12345", "1234567", "12a456"])
def test_login_exige_clave_de_6_digitos(clave):
    with pytest.raises(ValidationError):
        LoginCrear(
            tipo_documento="DNI",
            documento="45678912",
            numero_tarjeta="4557891234567890",
            clave=clave,
            id_teclado=uuid.uuid4(),
        )
