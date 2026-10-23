import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from app.schemas.comunes import EsquemaEntrada, EsquemaSalida, Moneda, PruebaMFA

CCI = Annotated[str, StringConstraints(pattern=r"^\d{20}$")]
CuentaDestino = Annotated[str, StringConstraints(pattern=r"^\d{3}-\d{8}-\d-\d{2}$")]


class TitularSalida(EsquemaSalida):
    cci: str
    titular: str = Field(description="Nombre parcialmente oculto, por ejemplo 'Ana M*** R***'")


class DestinoUnico(EsquemaEntrada):
    cci_destino: CCI | None = None
    cuenta_destino: CuentaDestino | None = None

    @model_validator(mode="after")
    def validar_un_destino(self) -> Self:
        if (self.cci_destino is None) == (self.cuenta_destino is None):
            raise ValueError("indique exactamente uno: cci_destino o cuenta_destino")
        return self


class DatosTransferencia(DestinoUnico):
    id_cuenta_origen: uuid.UUID
    monto: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    moneda: Moneda


class TransferenciaCrear(DatosTransferencia):
    step_up: PruebaMFA


class TransferenciaSalida(EsquemaSalida):
    id_transferencia: uuid.UUID
    estado: Literal["pendiente", "completada", "rechazada"]
    monto: Decimal
    moneda: Moneda
    titular_destino: str
    saldo_resultante: Decimal
    fecha: datetime
