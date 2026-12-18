import os

import pytest
from cryptography.exceptions import InvalidTag

from app.seguridad.cifrado import cifrar, descifrar, hmac_busqueda
from app.seguridad.claves import hashear_clave, verificar_clave


def test_cifrar_y_descifrar_devuelve_el_original():
    assert descifrar(cifrar("45678912")) == "45678912"


def test_cifrado_no_contiene_el_texto_y_cambia_cada_vez():
    primero, segundo = cifrar("45678912"), cifrar("45678912")
    assert b"45678912" not in primero
    assert primero != segundo  # nonce aleatorio


def test_descifrar_con_otra_clave_falla():
    with pytest.raises(InvalidTag):
        descifrar(cifrar("45678912"), clave=os.urandom(32))


def test_descifrar_dato_alterado_falla():
    dato = bytearray(cifrar("45678912"))
    dato[-1] ^= 1
    with pytest.raises(InvalidTag):
        descifrar(bytes(dato))


def test_hmac_es_determinista_y_depende_de_la_clave():
    primero, segundo = hmac_busqueda("45678912"), hmac_busqueda("45678912")
    assert primero == segundo
    assert hmac_busqueda("45678912") != hmac_busqueda("45678913")
    assert hmac_busqueda("45678912") != hmac_busqueda("45678912", clave=os.urandom(32))
    assert len(hmac_busqueda("45678912")) == 64


def test_clave_argon2():
    clave_hash = hashear_clave("123456")
    assert clave_hash.startswith("$argon2")
    assert verificar_clave("123456", clave_hash)
    assert not verificar_clave("654321", clave_hash)
