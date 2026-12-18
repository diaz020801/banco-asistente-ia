import uuid
from typing import Literal

from app.schemas.comunes import EsquemaEntrada, EsquemaSalida, PruebaMFA

EstadoTarjeta = Literal["activa", "bloqueo_temporal", "bloqueada"]


class TarjetaSalida(EsquemaSalida):
    id_tarjeta: uuid.UUID
    id_cuenta: uuid.UUID
    ultimos4: str
    estado: EstadoTarjeta


class BloqueoCrear(EsquemaEntrada):
    tipo: Literal["bloqueo_temporal", "bloqueada"]
    step_up: PruebaMFA
