"""Desafíos de huella: creación y verificación de la firma (B1-08).

La verificación NO hace commit ni cuenta intentos: eso lo hace `mfa.verificar_biometria`, que
comparte el contador de 3 intentos con el TOTP.
"""

import base64
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DesafioBiometrico, Dispositivo
from app.schemas.auth import DesafioSalida
from app.seguridad.biometria import firma_valida, generar_valor
from app.seguridad.cifrado import descifrar
from app.services.errores import NoEncontradoError

VIDA_DESAFIO = timedelta(minutes=2)


def ahora() -> datetime:
    return datetime.now(UTC)


async def crear_desafio(
    db: AsyncSession, id_cliente: uuid.UUID, id_dispositivo: uuid.UUID, proposito: str
) -> DesafioSalida:
    dispositivo = await db.scalar(
        select(Dispositivo).where(
            Dispositivo.id_dispositivo == id_dispositivo,
            Dispositivo.id_cliente == id_cliente,
            Dispositivo.is_active.is_(True),
        )
    )
    if dispositivo is None:
        raise NoEncontradoError("Dispositivo no encontrado")
    desafio = DesafioBiometrico(
        id_dispositivo=id_dispositivo,
        valor=generar_valor(),
        proposito=proposito,
        expira_en=ahora() + VIDA_DESAFIO,
    )
    db.add(desafio)
    await db.commit()
    return DesafioSalida(
        id_desafio=desafio.id_desafio, valor=desafio.valor, expira_en=desafio.expira_en
    )


async def verificar_desafio(
    db: AsyncSession, id_cliente: uuid.UUID, id_desafio: uuid.UUID, firma: str, proposito: str
) -> bool:
    """True si la firma es correcta y el desafío es del cliente, vigente, sin usar y para este
    propósito. Cualquier intento consume el desafío: cada uno sirve para un solo intento."""
    fila = (
        await db.execute(
            select(DesafioBiometrico, Dispositivo)
            .join(Dispositivo, Dispositivo.id_dispositivo == DesafioBiometrico.id_dispositivo)
            .where(
                DesafioBiometrico.id_desafio == id_desafio,
                Dispositivo.id_cliente == id_cliente,
                Dispositivo.is_active.is_(True),
            )
            .with_for_update(of=DesafioBiometrico)
        )
    ).first()
    if fila is None:
        return False
    desafio, dispositivo = fila
    if desafio.usado or desafio.expira_en <= ahora() or desafio.proposito != proposito:
        return False
    desafio.usado = True
    clave = base64.b64decode(descifrar(dispositivo.clave_dispositivo_cifrada))
    if not firma_valida(clave, desafio.valor, firma):
        return False
    dispositivo.ultimo_uso = ahora()
    return True
