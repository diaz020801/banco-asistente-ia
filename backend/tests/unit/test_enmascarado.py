import re

import pytest

from app.services.ia.enmascarado import enmascarar, pasa_luhn


@pytest.mark.parametrize(
    ("texto", "dato", "marcador"),
    [
        ("mi dni es 45678912", "45678912", "[DNI_1]"),
        ("transfiere al 00219314567891203518", "00219314567891203518", "[CCI_1]"),
        ("bloquea la 4557891234567890", "4557891234567890", "[TARJETA_1]"),
        ("bloquea la 4557 8912 3456 7890 ya", "4557 8912 3456 7890", "[TARJETA_1]"),
        ("mi cuenta 193-45678912-0-35 por favor", "193-45678912-0-35", "[CUENTA_1]"),
        ("escribe a carlos.quispe@example.com", "carlos.quispe@example.com", "[CORREO_1]"),
        ("llámame al 987654321", "987654321", "[TELEFONO_1]"),
        ("mi celular es +51 987 654 321", "+51 987 654 321", "[TELEFONO_1]"),
        ("mi RUC es 20123456789", "20123456789", "[DOCUMENTO_1]"),
    ],
)
def test_cada_tipo_de_dato_se_enmascara(texto, dato, marcador):
    resultado = enmascarar(texto)
    assert dato not in resultado.texto
    assert marcador in resultado.texto
    assert resultado.originales[marcador] == dato


def test_numero_largo_que_no_pasa_luhn_igual_se_oculta():
    resultado = enmascarar("la tarjeta 4557891234567891")
    assert "4557891234567891" not in resultado.texto
    assert "[NUMERO_1]" in resultado.texto


def test_varios_datos_y_repetidos():
    texto = "dni 45678912 y 70123456, repito 45678912"
    resultado = enmascarar(texto)
    assert resultado.texto == "dni [DNI_1] y [DNI_2], repito [DNI_1]"
    assert not re.search(r"\d{8}", resultado.texto)


def test_montos_y_fechas_no_se_tocan():
    texto = "transfiere S/ 1500.50 el 25/10 a [CCI_1], son 3 cuotas"
    assert enmascarar(texto).texto == texto


def test_marcadores_de_la_app_se_respetan():
    texto = "bloquea mi tarjeta [TARJETA_1] terminada en 7890"
    assert enmascarar(texto).texto == texto


def test_no_choca_con_los_marcadores_de_la_app():
    resultado = enmascarar("de [CCI_1] a 00219311223344012012")
    assert resultado.texto == "de [CCI_1] a [CCI_2]"
    assert resultado.originales == {"[CCI_2]": "00219311223344012012"}


def test_luhn():
    assert pasa_luhn("4111111111111111")
    assert not pasa_luhn("4111111111111112")
