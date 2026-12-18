import uuid

from sqlalchemy import CheckConstraint, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class Cliente(Auditoria, Base):
    """El documento va cifrado con AES-256-GCM y se busca por su HMAC (RNF-02)."""

    __tablename__ = "cliente"
    __table_args__ = (
        CheckConstraint("tipo_documento IN ('DNI', 'CE', 'RUC')", name="tipo_documento"),
    )

    id_cliente: Mapped[uuid.UUID] = pk_uuid()
    tipo_documento: Mapped[str] = mapped_column(String(3))
    documento_cifrado: Mapped[bytes] = mapped_column(LargeBinary)
    documento_hash: Mapped[str] = mapped_column(String(64), unique=True)
    nombres: Mapped[str] = mapped_column(String(100))
    apellidos: Mapped[str] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(150))
    telefono: Mapped[str | None] = mapped_column(String(20))
