import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class Derivacion(Auditoria, Base):
    """Paso a un asesor humano cuando la confianza es < 0.80 (RNF-05)."""

    __tablename__ = "derivacion"
    __table_args__ = (
        CheckConstraint("estado IN ('pendiente', 'atendida', 'cerrada')", name="estado"),
    )

    id_derivacion: Mapped[uuid.UUID] = pk_uuid()
    id_conversacion: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversacion.id_conversacion"), index=True
    )
    id_asesor: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("asesor.id_asesor"))
    motivo: Mapped[str] = mapped_column(String(200))
    estado: Mapped[str] = mapped_column(String(10), server_default="pendiente")
