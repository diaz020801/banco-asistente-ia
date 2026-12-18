"""Transferencia a medias en el chat (pruebas en el celular, 25/10/2026).

El clasificador lee cada mensaje solo. Si el asistente pidió el monto o la cuenta de destino, el
siguiente mensaje ("500", "[CCI_1]") no decía nada por sí mismo y se derivaba al asesor. Lo que
ya dio el cliente se guarda aquí hasta que llegue lo que falta.

Va en Redis (5 min) y cifrado con AES-256-GCM porque lleva el CCI o la cuenta reales: nunca en
`mensaje`, en los logs ni en lo que ve el modelo.
"""

import base64
import json
import re
import uuid
from dataclasses import asdict, dataclass
from decimal import Decimal

from redis.asyncio import Redis

from app.seguridad.cifrado import cifrar, descifrar
from app.services.ia.clasificador import MARCADOR, Clasificacion, a_decimal

PREFIJO = "chat:borrador:"
VIDA_S = 300
NUMERO_SUELTO = re.compile(r"\d[\d.,]*")


@dataclass(frozen=True)
class Borrador:
    monto: Decimal | None = None
    moneda: str | None = None
    cci: str | None = None
    numero: str | None = None


def _clave(id_conversacion: uuid.UUID) -> str:
    return f"{PREFIJO}{id_conversacion}"


async def guardar(redis: Redis, id_conversacion: uuid.UUID, borrador: Borrador) -> None:
    datos = {k: (str(v) if v is not None else None) for k, v in asdict(borrador).items()}
    cifrado = base64.b64encode(cifrar(json.dumps(datos))).decode()
    await redis.set(_clave(id_conversacion), cifrado, ex=VIDA_S)


async def leer(redis: Redis, id_conversacion: uuid.UUID) -> Borrador | None:
    guardado = await redis.get(_clave(id_conversacion))
    if guardado is None:
        return None
    datos = json.loads(descifrar(base64.b64decode(guardado)))
    monto = datos.get("monto")
    return Borrador(
        Decimal(monto) if monto else None,
        datos.get("moneda"),
        datos.get("cci"),
        datos.get("numero"),
    )


async def borrar(redis: Redis, id_conversacion: uuid.UUID) -> None:
    await redis.delete(_clave(id_conversacion))


def monto_suelto(texto: str) -> Decimal | None:
    """Con una transferencia a medias, "500" o "500 y su cci es…" ya es el monto."""
    sin_marcadores = MARCADOR.sub(" ", texto)
    for candidato in NUMERO_SUELTO.findall(sin_marcadores):
        if (monto := a_decimal(candidato)) is not None:
            return monto
    return None


def completa(reglas: Clasificacion | None, texto: str) -> bool:
    """¿El mensaje sigue la transferencia pendiente? Trae un monto o una cuenta y las reglas no
    vieron OTRO pedido ("¿cuánto tengo?" deja la transferencia de lado)."""
    if reglas is not None and reglas.intencion != "transferir":
        return False
    destino = any(m.startswith(("[CCI_", "[CUENTA_")) for m in MARCADOR.findall(texto.upper()))
    return destino or monto_suelto(texto) is not None
