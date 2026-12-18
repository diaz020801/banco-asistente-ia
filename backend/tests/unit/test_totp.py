import base64

import pyotp

from app.seguridad import totp

SECRETO = "JBSWY3DPEHPK3PXP"
INSTANTE = 1_800_000_000.0  # un instante fijo: la prueba no depende del reloj


def codigo_en(segundos: float) -> str:
    return pyotp.TOTP(SECRETO).at(segundos)


def test_codigo_actual_es_valido():
    paso = totp.verificar_codigo(SECRETO, codigo_en(INSTANTE), None, INSTANTE)
    assert paso == totp.paso_actual(INSTANTE)


def test_acepta_un_intervalo_de_desfase_y_no_dos():
    for desfase in (-30, 30):
        assert totp.verificar_codigo(SECRETO, codigo_en(INSTANTE + desfase), None, INSTANTE)
    for desfase in (-60, 60):
        assert totp.verificar_codigo(SECRETO, codigo_en(INSTANTE + desfase), None, INSTANTE) is None


def test_codigo_incorrecto_se_rechaza():
    correcto = codigo_en(INSTANTE)
    incorrecto = f"{(int(correcto) + 1) % 1_000_000:06d}"
    assert totp.verificar_codigo(SECRETO, incorrecto, None, INSTANTE) is None


def test_un_codigo_ya_usado_no_sirve_otra_vez():
    paso = totp.verificar_codigo(SECRETO, codigo_en(INSTANTE), None, INSTANTE)
    assert totp.verificar_codigo(SECRETO, codigo_en(INSTANTE), paso, INSTANTE) is None
    # Ni uno anterior, aunque esté dentro de la ventana.
    assert totp.verificar_codigo(SECRETO, codigo_en(INSTANTE - 30), paso, INSTANTE) is None
    # El siguiente intervalo sí.
    assert totp.verificar_codigo(SECRETO, codigo_en(INSTANTE + 30), paso, INSTANTE) == paso + 1


def test_uri_y_qr():
    uri = totp.uri_enrolamiento(SECRETO, "Carlos")
    assert uri.startswith("otpauth://totp/")
    assert f"secret={SECRETO}" in uri
    assert "issuer=Banco%20Amazonico" in uri
    png = base64.b64decode(totp.qr_png_base64(uri))
    assert png.startswith(b"\x89PNG")


def test_secretos_distintos_cada_vez():
    primero, segundo = totp.generar_secreto(), totp.generar_secreto()
    assert primero != segundo
    assert len(totp.generar_secreto()) >= 32
