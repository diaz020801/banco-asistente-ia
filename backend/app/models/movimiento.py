import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class Movimiento(Auditoria, Base):
    __tablename__ = "movimiento"
    __table_args__ = (
        CheckConstraint("tipo IN ('cargo', 'abono')", name="tipo"),
        CheckConstraint("monto > 0", name="monto_positivo"),
        CheckConstraint("saldo_resultante >= 0", name="saldo_resultante_no_negativo"),
        Index("ix_movimiento_id_cuenta_created_at", "id_cuenta", "created_at"),
    )

    id_movimiento: Mapped[uuid.UUID] = pk_uuid()
    id_cuenta: Mapped[uuid.UUID] = mapped_column(ForeignKey("cuenta.id_cuenta"))
    tipo: Mapped[str] = mapped_column(String(5))
    monto: Mapped[Decimal]
    descripcion: Mapped[str] = mapped_column(String(150))
    canal: Mapped[str] = mapped_column(String(30))
    saldo_resultante: Mapped[Decimal]
