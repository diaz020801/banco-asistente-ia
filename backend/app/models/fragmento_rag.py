import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid

DIMENSION_EMBEDDING = 1024  # bge-m3


class FragmentoRAG(Auditoria, Base):
    __tablename__ = "fragmento_rag"
    __table_args__ = (
        Index(
            "ix_fragmento_rag_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id_fragmento: Mapped[uuid.UUID] = pk_uuid()
    id_documento: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documento_rag.id_documento"), index=True
    )
    contenido: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(DIMENSION_EMBEDDING))
