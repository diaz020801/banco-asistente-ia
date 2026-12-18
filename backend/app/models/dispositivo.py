import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class Dispositivo(Auditoria, Base):
    """Celular registrado para la huella. Su clave HMAC se guarda cifrada con AES-256."""

    __tablename__ = "dispositivo"

    id_dispositivo: Mapped[uuid.UUID] = pk_uuid()
    id_cliente: Mapped[uuid.UUID] = mapped_column(ForeignKey("cliente.id_cliente"), index=True)
    nombre: Mapped[str] = mapped_column(String(100))
    clave_dispositivo_cifrada: Mapped[bytes] = mapped_column(LargeBinary)
    ultimo_uso: Mapped[datetime | None]
