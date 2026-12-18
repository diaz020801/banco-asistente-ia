import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Auditoria, Base, pk_uuid


class Mensaje(Auditoria, Base):
    """Solo texto enmascarado (RNF-02). Los tiempos alimentan la medición de RNF-01."""

    __tablename__ = "mensaje"
    __table_args__ = (
        CheckConstraint("rol IN ('cliente', 'asistente', 'asesor')", name="rol"),
        CheckConstraint("confianza BETWEEN 0 AND 1", name="confianza_rango"),
        CheckConstraint("origen IN ('plantilla', 'cache', 'llm', 'asesor')", name="origen"),
    )

    id_mensaje: Mapped[uuid.UUID] = pk_uuid()
    id_conversacion: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversacion.id_conversacion"), index=True
    )
    rol: Mapped[str] = mapped_column(String(10))
    contenido_enmascarado: Mapped[str] = mapped_column(Text)
    intencion: Mapped[str | None] = mapped_column(String(40))
    confianza: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    origen: Mapped[str | None] = mapped_column(String(10))
    ttft_ms: Mapped[int | None]
    latencia_total_ms: Mapped[int | None]
    trace_id: Mapped[str | None] = mapped_column(String(64), index=True)
