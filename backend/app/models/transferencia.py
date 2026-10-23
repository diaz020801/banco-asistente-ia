import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class Transferencia(Auditoria, Base):
    """Débito y crédito van en una sola transacción con FOR UPDATE (capa 3)."""

    __tablename__ = "transferencia"
    __table_args__ = (
        CheckConstraint("monto > 0", name="monto_positivo"),
        CheckConstraint("moneda IN ('PEN', 'USD')", name="moneda"),
        CheckConstraint("estado IN ('pendiente', 'completada', 'rechazada')", name="estado"),
        CheckConstraint(
            "cuenta_destino IS NOT NULL OR cci_destino IS NOT NULL", name="tiene_destino"
        ),
    )

    id_transferencia: Mapped[uuid.UUID] = pk_uuid()
    id_cuenta_origen: Mapped[uuid.UUID] = mapped_column(ForeignKey("cuenta.id_cuenta"), index=True)
    cuenta_destino: Mapped[str | None] = mapped_column(String(20))
    cci_destino: Mapped[str | None] = mapped_column(String(20))
    titular_destino: Mapped[str] = mapped_column(String(200))
    monto: Mapped[Decimal]
    moneda: Mapped[str] = mapped_column(String(3))
    estado: Mapped[str] = mapped_column(String(10), server_default="pendiente")
    clave_idempotencia: Mapped[str] = mapped_column(String(100), unique=True)
