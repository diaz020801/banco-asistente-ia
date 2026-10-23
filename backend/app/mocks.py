"""Datos fijos de los endpoints que siguen siendo mock.

TEMPORAL: asesor (capa 6), admin de modelos (capa 7) y biometría (B1-08).
Los identificadores son fijos para que el frontend pueda escribir sus pruebas contra ellos.
"""

import uuid
from datetime import UTC, datetime

from app.schemas.admin import ModeloSalida
from app.schemas.asesor import DerivacionSalida

AHORA = datetime(2026, 10, 22, 15, 0, tzinfo=UTC)

ID_CONVERSACION = uuid.UUID("00000000-0000-4000-8000-000000000301")
ID_DERIVACION = uuid.UUID("00000000-0000-4000-8000-000000000501")
ID_MODELO_AZUL = uuid.UUID("00000000-0000-4000-8000-000000000601")
ID_MODELO_VERDE = uuid.UUID("00000000-0000-4000-8000-000000000602")

MODELOS = [
    ModeloSalida(
        id_modelo=ID_MODELO_AZUL, nombre="llama3.1:8b", version="1.0", color="azul", activo=True
    ),
    ModeloSalida(
        id_modelo=ID_MODELO_VERDE, nombre="llama3.1:8b", version="1.1", color="verde", activo=False
    ),
]

DERIVACIONES = [
    DerivacionSalida(
        id_derivacion=ID_DERIVACION,
        id_conversacion=ID_CONVERSACION,
        motivo="confianza 0.62 < 0.80",
        estado="pendiente",
        fecha=AHORA,
    )
]

TOKEN_MOCK = "mock.jwt.token"  # noqa: S105 - no es una clave real
