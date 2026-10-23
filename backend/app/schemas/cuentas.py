import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import AliasChoices, Field

from app.schemas.comunes import EsquemaSalida, Moneda


class CuentaSalida(EsquemaSalida):
    id_cuenta: uuid.UUID
    tipo: Literal["ahorro", "corriente"]
    nombre: str
    moneda: Moneda
    numero: str
    cci: str
    saldo: Decimal


class PosicionSalida(EsquemaSalida):
    nombres: str
    cuentas: list[CuentaSalida]


class MovimientoSalida(EsquemaSalida):
    id_movimiento: uuid.UUID
    tipo: Literal["cargo", "abono"]
    monto: Decimal
    descripcion: str
    canal: str
    saldo_resultante: Decimal
    fecha: datetime = Field(validation_alias=AliasChoices("fecha", "created_at"))
