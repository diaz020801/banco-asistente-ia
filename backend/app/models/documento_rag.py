import uuid

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class DocumentoRAG(Auditoria, Base):
    """Documento oficial del banco (tarifario, FAQ, condiciones) para el RAG."""

    __tablename__ = "documento_rag"

    id_documento: Mapped[uuid.UUID] = pk_uuid()
    titulo: Mapped[str] = mapped_column(String(200))
    fuente: Mapped[str] = mapped_column(String(200))
    version: Mapped[str] = mapped_column(String(30))
