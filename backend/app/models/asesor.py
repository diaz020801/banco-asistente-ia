import uuid

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class Asesor(Auditoria, Base):
    __tablename__ = "asesor"

    id_asesor: Mapped[uuid.UUID] = pk_uuid()
    nombres: Mapped[str] = mapped_column(String(150))
    especialidad: Mapped[str] = mapped_column(String(100))
