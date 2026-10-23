import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class Conversacion(Auditoria, Base):
    """Guarda con qué modelo empezó: las conversaciones en curso terminan con él (RNF-04)."""

    __tablename__ = "conversacion"
    __table_args__ = (
        CheckConstraint("estado IN ('activa', 'derivada', 'cerrada')", name="estado"),
    )

    id_conversacion: Mapped[uuid.UUID] = pk_uuid()
    id_cliente: Mapped[uuid.UUID] = mapped_column(ForeignKey("cliente.id_cliente"), index=True)
    id_modelo: Mapped[uuid.UUID] = mapped_column(ForeignKey("modelo_ia.id_modelo"))
    estado: Mapped[str] = mapped_column(String(10), server_default="activa")
