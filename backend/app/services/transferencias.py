"""Transferencias entre cuentas del banco (B1-10).

Débito y crédito van en UNA transacción: las dos cuentas se bloquean con SELECT ... FOR UPDATE,
siempre en el mismo orden (por id) para que dos transferencias cruzadas no se bloqueen entre sí.
La clave de idempotencia se guarda como SHA-256 de (cliente + clave): así dos clientes no chocan y
cabe en la columna aunque la clave del cliente sea larga.
"""

import hashlib
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Cliente, Cuenta, Movimiento, Transferencia
from app.schemas.transferencias import TitularSalida, TransferenciaCrear
from app.services.cuentas import cuenta_del_cliente
from app.services.errores import ConflictoError, NoEncontradoError, SolicitudInvalidaError

CANAL = "app"


@dataclass(frozen=True)
class ResultadoTransferencia:
    transferencia: Transferencia
    saldo_resultante: Decimal


def ocultar_nombre(nombres: str, apellidos: str) -> str:
    """'Ana María', 'Rojas Torres' → 'Ana M*** R*** T***' (primer nombre completo)."""
    primero, *resto = nombres.split()
    return " ".join([primero, *(f"{p[0]}***" for p in [*resto, *apellidos.split()])])


def hash_idempotencia(id_cliente: uuid.UUID, clave: str) -> str:
    return hashlib.sha256(f"{id_cliente}:{clave}".encode()).hexdigest()


async def _cuenta_por_destino(db: AsyncSession, cci: str | None, numero: str | None) -> Cuenta:
    cuenta = await db.scalar(
        select(Cuenta).where(
            or_(Cuenta.cci == cci, Cuenta.numero == numero), Cuenta.is_active.is_(True)
        )
    )
    if cuenta is None:
        raise NoEncontradoError("Cuenta de destino no encontrada")
    return cuenta


async def titular_por_cci(db: AsyncSession, cci: str) -> TitularSalida:
    cuenta = await _cuenta_por_destino(db, cci, None)
    cliente = await db.get(Cliente, cuenta.id_cliente)
    return TitularSalida(cci=cci, titular=ocultar_nombre(cliente.nombres, cliente.apellidos))


async def verificar_idempotencia(db: AsyncSession, id_cliente: uuid.UUID, clave: str) -> None:
    """409 con el id original si la clave ya se usó. Se llama ANTES del step-up: un reintento
    no debe gastar otro código TOTP para enterarse de que la primera vez sí funcionó."""
    original = await db.scalar(
        select(Transferencia.id_transferencia).where(
            Transferencia.clave_idempotencia == hash_idempotencia(id_cliente, clave)
        )
    )
    if original is not None:
        raise ConflictoError("Esta transferencia ya se procesó", id_transferencia=str(original))


async def _bloquear_cuentas(db: AsyncSession, *ids: uuid.UUID) -> dict[uuid.UUID, Cuenta]:
    consulta = (
        select(Cuenta)
        .where(Cuenta.id_cuenta.in_(ids))
        .order_by(Cuenta.id_cuenta)
        .with_for_update()
        .execution_options(populate_existing=True)  # saldos frescos tras esperar el bloqueo
    )
    return {c.id_cuenta: c for c in await db.scalars(consulta)}


def _validar(origen: Cuenta, destino: Cuenta, datos: TransferenciaCrear) -> None:
    if origen.id_cuenta == destino.id_cuenta:
        raise SolicitudInvalidaError("La cuenta de origen y la de destino son la misma")
    if not origen.moneda == destino.moneda == datos.moneda:
        raise SolicitudInvalidaError("Las cuentas y la transferencia deben tener la misma moneda")
    if origen.saldo < datos.monto:
        raise SolicitudInvalidaError("Saldo insuficiente")


async def _nombre_oculto(db: AsyncSession, id_cliente: uuid.UUID) -> str:
    cliente = await db.get(Cliente, id_cliente)
    return ocultar_nombre(cliente.nombres, cliente.apellidos)


async def transferir(
    db: AsyncSession, id_cliente: uuid.UUID, datos: TransferenciaCrear, clave: str
) -> ResultadoTransferencia:
    """Ejecuta la transferencia dentro de la transacción en curso (el llamador hace commit)."""
    origen = await cuenta_del_cliente(db, id_cliente, datos.id_cuenta_origen)
    destino = await _cuenta_por_destino(db, datos.cci_destino, datos.cuenta_destino)
    cuentas = await _bloquear_cuentas(db, origen.id_cuenta, destino.id_cuenta)
    origen, destino = cuentas[origen.id_cuenta], cuentas[destino.id_cuenta]
    _validar(origen, destino, datos)

    titular = await _nombre_oculto(db, destino.id_cliente)
    ordenante = await _nombre_oculto(db, origen.id_cliente)
    origen.saldo -= datos.monto
    destino.saldo += datos.monto
    transferencia = Transferencia(
        id_cuenta_origen=origen.id_cuenta,
        cci_destino=destino.cci,
        titular_destino=titular,
        monto=datos.monto,
        moneda=datos.moneda,
        estado="completada",
        clave_idempotencia=hash_idempotencia(id_cliente, clave),
    )
    db.add_all(
        [
            transferencia,
            Movimiento(
                id_cuenta=origen.id_cuenta,
                tipo="cargo",
                monto=datos.monto,
                descripcion=f"Transferencia a {titular}",
                canal=CANAL,
                saldo_resultante=origen.saldo,
            ),
            Movimiento(
                id_cuenta=destino.id_cuenta,
                tipo="abono",
                monto=datos.monto,
                descripcion=f"Transferencia de {ordenante}",
                canal=CANAL,
                saldo_resultante=destino.saldo,
            ),
        ]
    )
    try:
        await db.flush()
    except IntegrityError:
        # Dos peticiones simultáneas con la misma clave: gana la primera, la otra recibe 409.
        await db.rollback()
        await verificar_idempotencia(db, id_cliente, clave)
        raise  # pragma: no cover - otra violación de integridad: que se vea
    return ResultadoTransferencia(transferencia, origen.saldo)
