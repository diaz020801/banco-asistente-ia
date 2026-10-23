"""Huella del dispositivo: clave por dispositivo + desafío firmado con HMAC-SHA256 (RNF-03).

La app guarda la clave protegida por la huella (almacenamiento seguro de Android). Sin huella no
hay clave, y sin clave no hay firma válida: el backend no confía en "la app dice que hubo huella".

Cada desafío lleva un `proposito` que lo liga a lo que se confirma. El servidor lo calcula a partir
de la operación REAL que recibe, así que una firma para "transferir S/ 10 a Ana" no sirve para
transferir S/ 1 000 ni para bloquear una tarjeta.
"""

import hashlib
import hmac
import json
import os
import secrets
import uuid
from decimal import Decimal

LONGITUD_CLAVE = 32
CENTAVOS = Decimal("0.01")
PROPOSITO_LOGIN = "login"


def generar_clave_dispositivo() -> bytes:
    return os.urandom(LONGITUD_CLAVE)


def generar_valor() -> str:
    return secrets.token_hex(LONGITUD_CLAVE)


def firmar(clave: bytes, valor: str) -> str:
    """Lo que hace la app tras la huella. Aquí se usa para verificar (y en las pruebas)."""
    return hmac.new(clave, valor.encode("utf-8"), hashlib.sha256).hexdigest()


def firma_valida(clave: bytes, valor: str, firma: str) -> bool:
    return hmac.compare_digest(firmar(clave, valor), firma)


def proposito_accion(id_accion: uuid.UUID) -> str:
    return f"accion:{id_accion}"


def proposito_bloqueo(id_tarjeta: uuid.UUID, estado: str) -> str:
    return f"bloqueo:{id_tarjeta}:{estado}"


def proposito_transferencia(
    id_cuenta_origen: uuid.UUID,
    cci_destino: str | None,
    cuenta_destino: str | None,
    monto: Decimal,
    moneda: str,
) -> str:
    """Hash de los datos que importan; el monto se normaliza ("10" y "10.00" son lo mismo)."""
    canonico = json.dumps(
        {
            "id_cuenta_origen": str(id_cuenta_origen),
            "cci_destino": cci_destino,
            "cuenta_destino": cuenta_destino,
            "monto": str(Decimal(monto).quantize(CENTAVOS)),
            "moneda": moneda,
        },
        sort_keys=True,
    )
    return f"transferencia:{hashlib.sha256(canonico.encode()).hexdigest()}"
