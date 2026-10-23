"""Datos fijos de los endpoints que siguen siendo mock.

TEMPORAL: bandeja del asesor (capa 6).
Los identificadores son fijos para que el frontend pueda escribir sus pruebas contra ellos.
"""

import uuid
from datetime import UTC, datetime

from app.schemas.asesor import DerivacionSalida

AHORA = datetime(2026, 10, 22, 15, 0, tzinfo=UTC)

ID_CONVERSACION = uuid.UUID("00000000-0000-4000-8000-000000000301")
ID_DERIVACION = uuid.UUID("00000000-0000-4000-8000-000000000501")

DERIVACIONES = [
    DerivacionSalida(
        id_derivacion=ID_DERIVACION,
        id_conversacion=ID_CONVERSACION,
        motivo="confianza 0.62 < 0.80",
        estado="pendiente",
        fecha=AHORA,
    )
]
