import uuid
from typing import Literal

from app.schemas.comunes import EsquemaSalida


class ModeloSalida(EsquemaSalida):
    id_modelo: uuid.UUID
    nombre: str
    version: str
    color: Literal["azul", "verde"]
    activo: bool
