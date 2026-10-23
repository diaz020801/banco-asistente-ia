import uuid

from sqlalchemy import CheckConstraint, Index, String, false, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class ModeloIA(Auditoria, Base):
    """Registro Blue-Green (RNF-04). Solo un modelo puede estar activo a la vez."""

    __tablename__ = "modelo_ia"
    __table_args__ = (
        CheckConstraint("color IN ('azul', 'verde')", name="color"),
        Index("uq_modelo_ia_un_activo", "activo", unique=True, postgresql_where=text("activo")),
    )

    id_modelo: Mapped[uuid.UUID] = pk_uuid()
    nombre: Mapped[str] = mapped_column(String(100))
    version: Mapped[str] = mapped_column(String(30))
    color: Mapped[str] = mapped_column(String(5), unique=True)
    activo: Mapped[bool] = mapped_column(server_default=false())
