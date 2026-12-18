"""Bitácora de auditoría: una fila por operación que cambia datos.

`detalle` lleva solo identificadores internos, estados y montos: nunca documento, CCI, número de
tarjeta, cuenta, correo ni teléfono. La IP se guarda como HMAC.
"""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import BitacoraAuditoria
from app.seguridad.cifrado import hmac_busqueda


def registrar_evento(
    db: AsyncSession,
    id_cliente: uuid.UUID,
    accion: str,
    detalle: dict[str, Any],
    trace_id: str | None,
    ip: str | None,
) -> None:
    """Agrega la fila a la transacción en curso: se guarda junto con la operación o no se guarda."""
    db.add(
        BitacoraAuditoria(
            id_cliente=id_cliente,
            accion=accion,
            detalle_json=detalle,
            trace_id=trace_id,
            ip_hash=hmac_busqueda(ip) if ip else None,
        )
    )
