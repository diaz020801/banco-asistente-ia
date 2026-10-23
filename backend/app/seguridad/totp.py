"""TOTP compatible con Google Authenticator (RFC 6238, 30 s, 6 dígitos) y su QR (RNF-03)."""

import base64
import hmac
import io
import time

import pyotp
import qrcode
from qrcode.image.pure import PyPNGImage

EMISOR = "Banco Amazonico"
VENTANA = 1  # acepta el intervalo anterior y el siguiente por desfase de reloj
INTERVALO_S = 30


def generar_secreto() -> str:
    return pyotp.random_base32()


def uri_enrolamiento(secreto: str, etiqueta: str) -> str:
    return pyotp.TOTP(secreto).provisioning_uri(name=etiqueta, issuer_name=EMISOR)


def qr_png_base64(uri: str) -> str:
    imagen = qrcode.make(uri, image_factory=PyPNGImage)
    buffer = io.BytesIO()
    imagen.save(buffer)
    return base64.b64encode(buffer.getvalue()).decode()


def paso_actual(instante: float | None = None) -> int:
    return int((instante if instante is not None else time.time()) // INTERVALO_S)


def verificar_codigo(
    secreto: str, codigo: str, ultimo_paso_usado: int | None, instante: float | None = None
) -> int | None:
    """Devuelve el intervalo del código si es válido y no se usó antes; si no, None.

    Rechazar intervalos ya usados impide reutilizar un código interceptado (anti-replay).
    """
    totp = pyotp.TOTP(secreto)
    actual = paso_actual(instante)
    for paso in range(actual - VENTANA, actual + VENTANA + 1):
        if ultimo_paso_usado is not None and paso <= ultimo_paso_usado:
            continue
        if hmac.compare_digest(totp.at(paso * INTERVALO_S), codigo):
            return paso
    return None
