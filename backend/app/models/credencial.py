import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class Credencial(Auditoria, Base):
    """Login: tarjeta (HMAC) + clave de 6 dígitos (Argon2). Bloqueo tras 3 intentos (RNF-03)."""

    __tablename__ = "credencial"
    __table_args__ = (CheckConstraint("intentos_fallidos >= 0", name="intentos_no_negativos"),)

    id_credencial: Mapped[uuid.UUID] = pk_uuid()
    id_cliente: Mapped[uuid.UUID] = mapped_column(ForeignKey("cliente.id_cliente"), unique=True)
    tarjeta_hash: Mapped[str] = mapped_column(String(64), index=True)
    clave_hash: Mapped[str] = mapped_column(String(255))
    totp_secreto_cifrado: Mapped[bytes | None] = mapped_column(LargeBinary)
    intentos_fallidos: Mapped[int] = mapped_column(server_default="0")
    bloqueado_hasta: Mapped[datetime | None]
