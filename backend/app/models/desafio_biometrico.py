import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, false
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class DesafioBiometrico(Auditoria, Base):
    """Número de un solo uso que la app firma con HMAC-SHA256 tras la huella.

    `proposito` liga el desafío a lo que se confirma ("login", "accion:<id>",
    "bloqueo:<id>:<estado>" o "transferencia:<sha256>"): una firma no sirve para otra operación
    aunque se intercepte.
    """

    __tablename__ = "desafio_biometrico"

    id_desafio: Mapped[uuid.UUID] = pk_uuid()
    id_dispositivo: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("dispositivo.id_dispositivo"), index=True
    )
    valor: Mapped[str] = mapped_column(String(64), unique=True)
    proposito: Mapped[str] = mapped_column(String(100), server_default="login")
    usado: Mapped[bool] = mapped_column(server_default=false())
    expira_en: Mapped[datetime]
