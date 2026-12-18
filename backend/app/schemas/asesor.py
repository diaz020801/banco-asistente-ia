import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, StringConstraints

from app.schemas.chat import MensajeSalida
from app.schemas.comunes import EsquemaEntrada, EsquemaSalida

EstadoDerivacion = Literal["pendiente", "atendida", "cerrada"]


class DerivacionSalida(EsquemaSalida):
    id_derivacion: uuid.UUID
    id_conversacion: uuid.UUID
    motivo: str
    estado: EstadoDerivacion
    fecha: datetime = Field(validation_alias=AliasChoices("fecha", "created_at"))


class DerivacionDetalleSalida(DerivacionSalida):
    """Con el historial de la conversación, siempre enmascarado (RNF-02)."""

    mensajes: list[MensajeSalida]


class MensajeAsesorCrear(EsquemaEntrada):
    contenido: Annotated[str, StringConstraints(min_length=1, max_length=1000)]
