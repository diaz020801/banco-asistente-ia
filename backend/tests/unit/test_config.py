import base64

import pytest
from pydantic import ValidationError

from app.config import Settings

CLAVE_VALIDA = base64.b64encode(b"k" * 32).decode()


def crear(**cambios) -> Settings:
    valores = {
        "database_url": "postgresql+asyncpg://u:p@localhost/db",
        "clave_cifrado_b64": CLAVE_VALIDA,
        "clave_hmac_b64": CLAVE_VALIDA,
        "jwt_secreto_b64": CLAVE_VALIDA,
    } | cambios
    return Settings(_env_file=None, **valores)


def test_clave_de_largo_incorrecto_se_rechaza():
    with pytest.raises(ValidationError):
        crear(clave_cifrado_b64=base64.b64encode(b"corta").decode())


def test_clave_que_no_es_base64_se_rechaza():
    with pytest.raises(ValidationError):
        crear(clave_hmac_b64="esto no es base64!!")


def test_claves_y_cors_se_decodifican():
    ajustes = crear(cors_origenes=" http://localhost:5173 , https://localhost ,")
    assert ajustes.clave_cifrado == b"k" * 32
    assert ajustes.clave_hmac == b"k" * 32
    assert ajustes.jwt_secreto == b"k" * 32
    assert ajustes.lista_cors == ["http://localhost:5173", "https://localhost"]


def test_clave_de_admin_es_opcional_pero_si_viene_se_valida():
    assert crear(admin_clave_b64=None).admin_clave_b64 is None
    assert crear(admin_clave_b64=CLAVE_VALIDA).admin_clave_b64 == CLAVE_VALIDA
    with pytest.raises(ValidationError):
        crear(admin_clave_b64="corta")


def test_las_claves_no_aparecen_al_imprimir_la_configuracion():
    assert CLAVE_VALIDA not in repr(crear())
