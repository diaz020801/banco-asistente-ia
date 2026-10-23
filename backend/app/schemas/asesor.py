import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import StringConstraints

from app.schemas.comunes import EsquemaEntrada, EsquemaSalida


class DerivacionSalida(EsquemaSalida):
    id_derivacion: uuid.UUID
    id_conversacion: uuid.UUID
    motivo: str
    estado: Literal["pendiente", "atendida", "cerrada"]
    fecha: datetime


class MensajeAsesorCrear(EsquemaEntrada):
    contenido: Annotated[str, StringConstraints(min_length=1, max_length=1000)]
