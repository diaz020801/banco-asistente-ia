"""AES-256-GCM para campos sensibles en reposo y HMAC-SHA256 para buscarlos (RNF-02).

- `cifrar` / `descifrar`: el valor guardado es nonce (12 bytes) + texto cifrado + tag, en bytes.
- `hmac_busqueda`: huella determinista para buscar por documento o tarjeta sin descifrar.
  Usa una clave secreta: un SHA-256 simple de un DNI (8 dígitos) se revierte por fuerza bruta.
"""

import hashlib
import hmac
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings

LONGITUD_NONCE = 12


def cifrar(texto: str, clave: bytes | None = None) -> bytes:
    clave = clave or get_settings().clave_cifrado
    nonce = os.urandom(LONGITUD_NONCE)
    return nonce + AESGCM(clave).encrypt(nonce, texto.encode("utf-8"), None)


def descifrar(dato: bytes, clave: bytes | None = None) -> str:
    clave = clave or get_settings().clave_cifrado
    nonce, cifrado = dato[:LONGITUD_NONCE], dato[LONGITUD_NONCE:]
    return AESGCM(clave).decrypt(nonce, cifrado, None).decode("utf-8")


def hmac_busqueda(valor: str, clave: bytes | None = None) -> str:
    clave = clave or get_settings().clave_hmac
    return hmac.new(clave, valor.encode("utf-8"), hashlib.sha256).hexdigest()
