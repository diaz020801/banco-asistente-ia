"""Carga datos de prueba del banco. Es idempotente: correrlo dos veces no duplica nada.

Uso (desde backend/):  python -m scripts.semilla

Los clientes de CLIENTES son ficticios (credenciales en backend/README.md). Para personas reales del
equipo (por ejemplo, un compañero que prueba la app) se usa scripts/clientes_locales.json: está en
.gitignore, así que sus datos nunca se suben al repositorio. Formato en
clientes_locales.example.json.
"""

import asyncio
import json
import random
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Asesor, Cliente, Credencial, Cuenta, ModeloIA, Movimiento, Tarjeta
from app.seguridad.cifrado import cifrar, hmac_busqueda
from app.seguridad.claves import hashear_clave

MOVIMIENTOS_POR_CLIENTE = 50
CLAVE_PRUEBA = "123456"
CREADO_POR = "semilla"
CENTAVOS = Decimal("0.01")
ARCHIVO_LOCAL = Path(__file__).with_name("clientes_locales.json")
# Blue-Green (RNF-04): el verde es banco-verde (infra/ollama/banco-verde.Modelfile).
MODELOS_IA = [
    ("azul", "llama3.1:8b", "1.0", True),
    ("verde", "banco-verde", "1.1", False),
]

DESCRIPCIONES_CARGO = [
    ("Compra Plaza Vea", "tarjeta"),
    ("Compra Tottus", "tarjeta"),
    ("Pago Luz del Sur", "app"),
    ("Pago Sedapal", "app"),
    ("Recarga Claro", "app"),
    ("Retiro cajero", "cajero"),
    ("Yape a contacto", "app"),
]
DESCRIPCIONES_ABONO = [
    ("Pago de haberes", "transferencia"),
    ("Depósito en ventanilla", "agencia"),
    ("Transferencia recibida", "transferencia"),
]


@dataclass(frozen=True)
class ClientePrueba:
    tipo_documento: str
    documento: str
    nombres: str
    apellidos: str
    email: str
    telefono: str
    prefijo_tarjeta: str
    cuenta_pen: str
    cuenta_usd: str
    saldo_pen: Decimal
    saldo_usd: Decimal
    clave: str = CLAVE_PRUEBA


CLIENTES = [
    ClientePrueba(
        "DNI", "45678912", "Carlos", "Quispe Mamani", "carlos.quispe@example.com",
        "987654321", "455789123456789", "193-45678912-0-35", "193-98765432-1-07",
        Decimal("4850.75"), Decimal("1200.00"),
    ),
    ClientePrueba(
        "DNI", "70123456", "Ana María", "Rojas Torres", "ana.rojas@example.com",
        "912345678", "455789555512345", "193-11223344-0-12", "193-55667788-1-90",
        Decimal("12340.10"), Decimal("350.00"),
    ),
    ClientePrueba(
        "CE", "001234567", "Luis", "Huamán Ccori", "luis.huaman@example.com",
        "956789123", "455789777798765", "193-22446688-0-41", "193-13579246-1-58",
        Decimal("980.40"), Decimal("0.00"),
    ),
    # Integrantes del equipo para la exposición: nombres reales, el resto de los datos es inventado.
    ClientePrueba(
        "DNI", "72418365", "Jorge Antonio", "Diaz Ancco", "jorge.diaz@example.com",
        "951482736", "455789314159265", "193-31415926-0-53", "193-27182818-1-28",
        Decimal("3500.00"), Decimal("150.00"), "482915",
    ),
    ClientePrueba(
        "DNI", "73529476", "Mark Anthony", "Villasante Aracayo", "mark.villasante@example.com",
        "962593847", "455789161803398", "193-16180339-0-87", "193-14142135-1-62",
        Decimal("200.00"), Decimal("50.00"), "222210",
    ),
    ClientePrueba(
        "DNI", "74630587", "Korven Joshua", "Pereira Rampas", "korven.pereira@example.com",
        "973604958", "455789235711131", "193-23571113-0-17", "193-19232931-1-37",
        Decimal("1800.00"), Decimal("75.00"), "735164",
    ),
    ClientePrueba(
        "DNI", "75741698", "William Dani", "Puma Mamani", "william.puma@example.com",
        "984715263", "455789577215664", "193-57721566-0-49", "193-66943029-1-71",
        Decimal("1200.00"), Decimal("80.00"), "619283",
    ),
    # Docente del curso, para que pruebe la app en la exposición (datos inventados).
    ClientePrueba(
        "DNI", "76852709", "Denys Alberto", "Jaramillo Peralta", "denys.jaramillo@example.com",
        "995826174", "455789662607015", "193-66260701-0-55", "193-29979245-1-80",
        Decimal("2500.00"), Decimal("100.00"), "590417",
    ),
]  # fmt: skip


def digito_luhn(parcial: str) -> str:
    """Dígito verificador para que el número de tarjeta pase el algoritmo de Luhn."""
    total = 0
    for i, caracter in enumerate(reversed(parcial)):
        digito = int(caracter)
        if i % 2 == 0:
            digito *= 2
            digito = digito - 9 if digito > 9 else digito
        total += digito
    return str((10 - total % 10) % 10)


def numero_tarjeta(prefijo: str) -> str:
    return prefijo + digito_luhn(prefijo)


def cci_de(numero_cuenta: str) -> str:
    """CCI de 20 dígitos: 002 (banco) + 193 (agencia) + 12 dígitos de la cuenta + 2 de control."""
    digitos = numero_cuenta.replace("-", "")
    return f"002193{digitos[3:]}"[:18].ljust(18, "0") + digitos[-2:]


def generar_movimientos(saldo_final: Decimal, semilla: int) -> list[dict]:
    """Movimientos hacia atrás desde el saldo final, para que saldo_resultante cuadre.

    Al retroceder, un abono baja el saldo anterior: solo se genera si alcanza el saldo.
    """
    azar = random.Random(semilla)
    ahora = datetime.now(UTC)
    saldo = saldo_final
    movimientos = []
    for i in range(MOVIMIENTOS_POR_CLIENTE):
        es_abono = azar.random() < 0.25 and saldo > Decimal("300")
        catalogo = DESCRIPCIONES_ABONO if es_abono else DESCRIPCIONES_CARGO
        descripcion, canal = azar.choice(catalogo)
        tope = min(Decimal("2500"), saldo) if es_abono else Decimal("400")
        monto = (Decimal(azar.uniform(5, float(tope)))).quantize(CENTAVOS)
        movimientos.append(
            {
                "tipo": "abono" if es_abono else "cargo",
                "monto": monto,
                "descripcion": descripcion,
                "canal": canal,
                "saldo_resultante": saldo,
                "created_at": ahora - timedelta(days=i, hours=azar.randint(0, 12)),
            }
        )
        saldo = saldo - monto if es_abono else saldo + monto
    return movimientos


async def sembrar_cliente(sesion: AsyncSession, datos: ClientePrueba, indice: int) -> bool:
    documento_hash = hmac_busqueda(datos.documento)
    existe = await sesion.scalar(select(Cliente).where(Cliente.documento_hash == documento_hash))
    if existe is not None:
        return False

    cliente = Cliente(
        tipo_documento=datos.tipo_documento,
        documento_cifrado=cifrar(datos.documento),
        documento_hash=documento_hash,
        nombres=datos.nombres,
        apellidos=datos.apellidos,
        email=datos.email,
        telefono=datos.telefono,
        created_by=CREADO_POR,
    )
    sesion.add(cliente)
    await sesion.flush()

    pan = numero_tarjeta(datos.prefijo_tarjeta)
    cuenta_pen = _cuenta(cliente, "Cuenta Simple Soles", "PEN", datos.cuenta_pen, datos.saldo_pen)
    cuenta_usd = _cuenta(cliente, "Cuenta Simple Dólares", "USD", datos.cuenta_usd, datos.saldo_usd)
    sesion.add_all([cuenta_pen, cuenta_usd])
    await sesion.flush()

    sesion.add_all(
        [
            Credencial(
                id_cliente=cliente.id_cliente,
                tarjeta_hash=hmac_busqueda(pan),
                clave_hash=hashear_clave(datos.clave),
                created_by=CREADO_POR,
            ),
            Tarjeta(
                id_cuenta=cuenta_pen.id_cuenta,
                ultimos4=pan[-4:],
                pan_hash=hmac_busqueda(pan),
                created_by=CREADO_POR,
            ),
        ]
    )
    sesion.add_all(
        Movimiento(id_cuenta=cuenta_pen.id_cuenta, created_by=CREADO_POR, **movimiento)
        for movimiento in generar_movimientos(datos.saldo_pen, semilla=indice)
    )
    return True


def _cuenta(cliente: Cliente, nombre: str, moneda: str, numero: str, saldo: Decimal) -> Cuenta:
    return Cuenta(
        id_cliente=cliente.id_cliente,
        tipo="ahorro",
        nombre=nombre,
        moneda=moneda,
        numero=numero,
        cci=cci_de(numero),
        saldo=saldo,
        created_by=CREADO_POR,
    )


async def sembrar_catalogos(sesion: AsyncSession) -> None:
    """Asesor de la derivación y los dos modelos Blue-Green (azul activo)."""
    if await sesion.scalar(select(Asesor).where(Asesor.nombres == "Martín Alvarado")) is None:
        sesion.add(
            Asesor(nombres="Martín Alvarado", especialidad="Banca personal", created_by=CREADO_POR)
        )
    existentes = {m.color: m for m in await sesion.scalars(select(ModeloIA))}
    for color, nombre, version, activo in MODELOS_IA:
        if color in existentes:
            # Catálogo: se sincronizan nombre y versión, pero NO cuál está activo.
            existentes[color].nombre, existentes[color].version = nombre, version
        else:
            sesion.add(
                ModeloIA(
                    nombre=nombre, version=version, color=color, activo=activo,
                    created_by=CREADO_POR,
                )
            )  # fmt: skip


# ---------------------------------------------------------------- clientes locales (no se suben)

FORMATOS_LOCALES = {
    "tipo_documento": re.compile(r"^(DNI|CE|RUC)$"),
    "documento": re.compile(r"^\d{8,12}$"),
    "prefijo_tarjeta": re.compile(r"^\d{15}$"),
    "cuenta_pen": re.compile(r"^\d{3}-\d{8}-\d-\d{2}$"),
    "cuenta_usd": re.compile(r"^\d{3}-\d{8}-\d-\d{2}$"),
    "clave": re.compile(r"^\d{6}$"),
}


def cliente_local(datos: dict) -> ClientePrueba:
    """Valida una entrada de clientes_locales.json: un error ahí no debe crear un cliente roto."""
    for campo, formato in FORMATOS_LOCALES.items():
        valor = str(datos.get(campo, CLAVE_PRUEBA if campo == "clave" else ""))
        if not formato.match(valor):
            raise ValueError(f"clientes_locales.json: '{campo}' inválido ({datos.get('nombres')})")
    saldos = {"saldo_pen": Decimal(datos["saldo_pen"]), "saldo_usd": Decimal(datos["saldo_usd"])}
    return ClientePrueba(**{**datos, **saldos})


def cargar_clientes_locales(ruta: Path = ARCHIVO_LOCAL) -> list[ClientePrueba]:
    if not ruta.exists():
        return []
    return [cliente_local(d) for d in json.loads(ruta.read_text(encoding="utf-8"))]


async def sembrar(sesion: AsyncSession, clientes: list[ClientePrueba] = CLIENTES) -> int:
    """Carga todo en una transacción. Devuelve cuántos clientes nuevos se crearon."""
    await sembrar_catalogos(sesion)
    creados = 0
    for indice, datos in enumerate(clientes):
        creados += await sembrar_cliente(sesion, datos, indice)
    await sesion.commit()
    return creados


async def main() -> None:
    from app.database import SesionLocal, motor

    clientes = CLIENTES + cargar_clientes_locales()
    async with SesionLocal() as sesion:
        creados = await sembrar(sesion, clientes)
    await motor.dispose()
    print(f"Semilla lista: {creados} clientes nuevos ({len(clientes)} en total).")  # noqa: T201


if __name__ == "__main__":
    asyncio.run(main())
