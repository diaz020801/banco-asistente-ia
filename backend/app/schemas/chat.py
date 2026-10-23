import re
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, Self

from pydantic import AliasChoices, Field, StringConstraints, model_validator

from app.schemas.comunes import EsquemaEntrada, EsquemaSalida
from app.services.ia.enmascarado import pasa_luhn


class ModeloResumen(EsquemaSalida):
    nombre: str
    version: str
    color: Literal["azul", "verde"]


class ConversacionSalida(EsquemaSalida):
    id_conversacion: uuid.UUID
    estado: Literal["activa", "derivada", "cerrada"]
    modelo: ModeloResumen


MarcadorSensible = Annotated[str, StringConstraints(pattern=r"^\[(CCI|CUENTA|TARJETA)_\d{1,2}\]$")]
ValorSensible = Annotated[str, StringConstraints(max_length=30)]
FORMATOS = {
    "CCI": re.compile(r"^\d{20}$"),
    "CUENTA": re.compile(r"^\d{3}-\d{8}-\d-\d{2}$"),
    "TARJETA": re.compile(r"^\d{13,19}$"),
}


class MensajeCrear(EsquemaEntrada):
    contenido: Annotated[str, StringConstraints(min_length=1, max_length=1000)]
    entidades: dict[MarcadorSensible, ValorSensible] = Field(
        default_factory=dict,
        max_length=5,
        description=(
            "Valores reales que la app reemplazó por marcadores (capa 1), p. ej. "
            '{"[CCI_1]": "00219314567891203518"}. Viajan por TLS, el servidor los usa solo para '
            "preparar la acción pendiente: nunca van al modelo ni se guardan en el historial."
        ),
    )

    @model_validator(mode="after")
    def validar_entidades(self) -> Self:
        for marcador, valor in self.entidades.items():
            if marcador not in self.contenido:
                raise ValueError(f"{marcador} no aparece en el mensaje")
            tipo = marcador[1:].split("_")[0]
            limpio = valor.replace(" ", "") if tipo == "TARJETA" else valor
            if not FORMATOS[tipo].match(limpio) or (tipo == "TARJETA" and not pasa_luhn(limpio)):
                raise ValueError(f"{marcador} no tiene un formato válido de {tipo}")
        return self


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
