import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import AliasChoices, Field, StringConstraints

from app.schemas.comunes import EsquemaEntrada, EsquemaSalida


class ModeloResumen(EsquemaSalida):
    nombre: str
    version: str
    color: Literal["azul", "verde"]


class ConversacionSalida(EsquemaSalida):
    id_conversacion: uuid.UUID
    estado: Literal["activa", "derivada", "cerrada"]
    modelo: ModeloResumen


class MensajeCrear(EsquemaEntrada):
    contenido: Annotated[str, StringConstraints(min_length=1, max_length=1000)]


class MensajeSalida(EsquemaSalida):
    id_mensaje: uuid.UUID
    rol: Literal["cliente", "asistente", "asesor"]
    contenido_enmascarado: str
    intencion: str | None = None
    confianza: Decimal | None = None
    fecha: datetime = Field(validation_alias=AliasChoices("fecha", "created_at"))


class ConversacionDetalleSalida(ConversacionSalida):
    mensajes: list[MensajeSalida]


class AccionSalida(EsquemaSalida):
    id_accion: uuid.UUID
    tipo: Literal["transferir", "bloquear_tarjeta"]
    estado: Literal["pendiente", "confirmada", "rechazada", "expirada"]
    resultado: dict[str, Any]
