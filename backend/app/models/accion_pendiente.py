import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class AccionPendiente(Auditoria, Base):
    """Lo que la IA propone y el cliente confirma con huella o TOTP (step-up)."""

    __tablename__ = "accion_pendiente"
    __table_args__ = (
        CheckConstraint("tipo IN ('transferir', 'bloquear_tarjeta')", name="tipo"),
        CheckConstraint(
            "estado IN ('pendiente', 'confirmada', 'rechazada', 'expirada')", name="estado"
        ),
    )

    id_accion: Mapped[uuid.UUID] = pk_uuid()
    id_conversacion: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversacion.id_conversacion"), index=True
    )
    tipo: Mapped[str] = mapped_column(String(20))
    datos_json: Mapped[dict[str, Any]]
    estado: Mapped[str] = mapped_column(String(10), server_default="pendiente")
    expira_en: Mapped[datetime]
