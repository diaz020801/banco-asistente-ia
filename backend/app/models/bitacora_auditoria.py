import uuid
from typing import Any

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class BitacoraAuditoria(Auditoria, Base):
    """Registro de cada operación. `detalle_json` nunca lleva datos personales."""

    __tablename__ = "bitacora_auditoria"

    id_bitacora: Mapped[uuid.UUID] = pk_uuid()
    id_cliente: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cliente.id_cliente"), index=True
    )
    accion: Mapped[str] = mapped_column(String(50))
    detalle_json: Mapped[dict[str, Any]]
    trace_id: Mapped[str | None] = mapped_column(String(64), index=True)
    ip_hash: Mapped[str | None] = mapped_column(String(64))
