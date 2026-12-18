import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class Tarjeta(Auditoria, Base):
    """Nunca se guarda el número completo: solo los últimos 4 dígitos y su HMAC."""

    __tablename__ = "tarjeta"
    __table_args__ = (
        CheckConstraint("estado IN ('activa', 'bloqueo_temporal', 'bloqueada')", name="estado"),
        CheckConstraint("ultimos4 ~ '^[0-9]{4}$'", name="ultimos4_formato"),
    )

    id_tarjeta: Mapped[uuid.UUID] = pk_uuid()
    id_cuenta: Mapped[uuid.UUID] = mapped_column(ForeignKey("cuenta.id_cuenta"), index=True)
    ultimos4: Mapped[str] = mapped_column(String(4))
    pan_hash: Mapped[str] = mapped_column(String(64), unique=True)
    estado: Mapped[str] = mapped_column(String(20), server_default="activa")
