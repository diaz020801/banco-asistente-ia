"""Datos fijos de los endpoints mock (capa 1).

TEMPORAL: los routers que usan este módulo se reemplazan por la lógica real en las capas 2-4.
Los identificadores son fijos para que el frontend pueda escribir sus pruebas contra ellos.
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.schemas.admin import ModeloSalida
from app.schemas.asesor import DerivacionSalida
from app.schemas.chat import ConversacionDetalleSalida, MensajeSalida, ModeloResumen
from app.schemas.cuentas import CuentaSalida, MovimientoSalida, PosicionSalida
from app.schemas.tarjetas import TarjetaSalida

AHORA = datetime(2026, 10, 22, 15, 0, tzinfo=UTC)

ID_CUENTA_PEN = uuid.UUID("00000000-0000-4000-8000-000000000101")
ID_CUENTA_USD = uuid.UUID("00000000-0000-4000-8000-000000000102")
ID_TARJETA = uuid.UUID("00000000-0000-4000-8000-000000000201")
ID_CONVERSACION = uuid.UUID("00000000-0000-4000-8000-000000000301")
ID_ACCION = uuid.UUID("00000000-0000-4000-8000-000000000401")
ID_DERIVACION = uuid.UUID("00000000-0000-4000-8000-000000000501")
ID_MODELO_AZUL = uuid.UUID("00000000-0000-4000-8000-000000000601")
ID_MODELO_VERDE = uuid.UUID("00000000-0000-4000-8000-000000000602")

CUENTAS = [
    CuentaSalida(
        id_cuenta=ID_CUENTA_PEN,
        tipo="ahorro",
        nombre="Cuenta Simple Soles",
        moneda="PEN",
        numero="193-45678912-0-35",
        cci="00219314567891203518",
        saldo=Decimal("4850.75"),
    ),
    CuentaSalida(
        id_cuenta=ID_CUENTA_USD,
        tipo="ahorro",
        nombre="Cuenta Simple Dólares",
        moneda="USD",
        numero="193-98765432-1-07",
        cci="00219319876543210713",
        saldo=Decimal("1200.00"),
    ),
]

POSICION = PosicionSalida(nombres="Carlos", cuentas=CUENTAS)

MOVIMIENTOS = {
    ID_CUENTA_PEN: [
        MovimientoSalida(
            id_movimiento=uuid.UUID(f"00000000-0000-4000-8000-0000000011{i:02d}"),
            tipo=tipo,
            monto=Decimal(monto),
            descripcion=descripcion,
            canal=canal,
            saldo_resultante=Decimal(saldo),
            fecha=AHORA - timedelta(days=i),
        )
        for i, (tipo, monto, descripcion, canal, saldo) in enumerate(
            [
                ("cargo", "45.90", "Compra Plaza Vea", "tarjeta", "4850.75"),
                ("abono", "1500.00", "Pago de haberes", "transferencia", "4896.65"),
                ("cargo", "120.00", "Recarga celular", "app", "3396.65"),
                ("cargo", "350.00", "Transferencia a Ana", "app", "3516.65"),
            ]
        )
    ],
    ID_CUENTA_USD: [
        MovimientoSalida(
            id_movimiento=uuid.UUID("00000000-0000-4000-8000-000000001201"),
            tipo="abono",
            monto=Decimal("200.00"),
            descripcion="Depósito en ventanilla",
            canal="agencia",
            saldo_resultante=Decimal("1200.00"),
            fecha=AHORA - timedelta(days=3),
        )
    ],
}

TARJETAS = [
    TarjetaSalida(id_tarjeta=ID_TARJETA, id_cuenta=ID_CUENTA_PEN, ultimos4="7890", estado="activa")
]

MODELOS = [
    ModeloSalida(
        id_modelo=ID_MODELO_AZUL, nombre="llama3.1:8b", version="1.0", color="azul", activo=True
    ),
    ModeloSalida(
        id_modelo=ID_MODELO_VERDE, nombre="llama3.1:8b", version="1.1", color="verde", activo=False
    ),
]

CONVERSACION = ConversacionDetalleSalida(
    id_conversacion=ID_CONVERSACION,
    estado="activa",
    modelo=ModeloResumen(nombre="llama3.1:8b", version="1.0", color="azul"),
    mensajes=[
        MensajeSalida(
            id_mensaje=uuid.UUID("00000000-0000-4000-8000-000000003101"),
            rol="cliente",
            contenido_enmascarado="bloquea mi tarjeta [TARJETA_1]",
            fecha=AHORA,
        ),
        MensajeSalida(
            id_mensaje=uuid.UUID("00000000-0000-4000-8000-000000003102"),
            rol="asistente",
            contenido_enmascarado="Preparé el bloqueo de tu tarjeta terminada en 7890.",
            intencion="bloquear_tarjeta",
            confianza=Decimal("0.990"),
            fecha=AHORA,
        ),
    ],
)

DERIVACIONES = [
    DerivacionSalida(
        id_derivacion=ID_DERIVACION,
        id_conversacion=ID_CONVERSACION,
        motivo="confianza 0.62 < 0.80",
        estado="pendiente",
        fecha=AHORA,
    )
]

TOKEN_MOCK = "mock.jwt.token"  # noqa: S105 - no es una clave real
