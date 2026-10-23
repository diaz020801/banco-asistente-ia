import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, false
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class Sesion(Auditoria, Base):
    """Auditoría de sesiones. La inactividad de 5 min se controla en Redis (RNF-03)."""

    __tablename__ = "sesion"
    __table_args__ = (CheckConstraint("metodo_mfa IN ('totp', 'biometria')", name="metodo_mfa"),)

    id_sesion: Mapped[uuid.UUID] = pk_uuid()
    id_cliente: Mapped[uuid.UUID] = mapped_column(ForeignKey("cliente.id_cliente"), index=True)
    jti: Mapped[str] = mapped_column(String(64), unique=True)
    metodo_mfa: Mapped[str | None] = mapped_column(String(10))
    ultimo_uso: Mapped[datetime]
    expira_en: Mapped[datetime]
    revocada: Mapped[bool] = mapped_column(server_default=false())
