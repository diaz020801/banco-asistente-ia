import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class Cuenta(Auditoria, Base):
    __tablename__ = "cuenta"
    __table_args__ = (
        CheckConstraint("saldo >= 0", name="saldo_no_negativo"),
        CheckConstraint("moneda IN ('PEN', 'USD')", name="moneda"),
        CheckConstraint("tipo IN ('ahorro', 'corriente')", name="tipo"),
    )

    id_cuenta: Mapped[uuid.UUID] = pk_uuid()
    id_cliente: Mapped[uuid.UUID] = mapped_column(ForeignKey("cliente.id_cliente"), index=True)
    tipo: Mapped[str] = mapped_column(String(10))
    nombre: Mapped[str] = mapped_column(String(60))
    moneda: Mapped[str] = mapped_column(String(3))
    numero: Mapped[str] = mapped_column(String(20), unique=True)
    cci: Mapped[str] = mapped_column(String(20), unique=True)
    saldo: Mapped[Decimal] = mapped_column(server_default="0")
