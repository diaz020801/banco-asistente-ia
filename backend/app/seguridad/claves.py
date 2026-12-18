"""Hash Argon2 de la clave de 6 dígitos (RNF-03)."""

from pwdlib import PasswordHash

_hasher = PasswordHash.recommended()


def hashear_clave(clave: str) -> str:
    return _hasher.hash(clave)


def verificar_clave(clave: str, clave_hash: str) -> bool:
    return _hasher.verify(clave, clave_hash)
