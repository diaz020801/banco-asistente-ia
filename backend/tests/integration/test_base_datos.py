"""Migración, restricciones de la base y semilla, contra PostgreSQL real."""

import uuid
from decimal import Decimal

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.models import (
    Base,
    Cliente,
    Credencial,
    Cuenta,
    ModeloIA,
    Movimiento,
    Tarjeta,
    Transferencia,
)
from app.seguridad.cifrado import descifrar
from app.seguridad.claves import verificar_clave
from scripts.semilla import (
    ARCHIVO_LOCAL,
    CLIENTES,
    MOVIMIENTOS_POR_CLIENTE,
    cargar_clientes_locales,
    numero_tarjeta,
    sembrar,
)

CAMPOS_AUDITORIA = {"created_at", "updated_at", "created_by", "is_active"}


def _diferencias(conexion) -> list:
    contexto = MigrationContext.configure(conexion)
    return compare_metadata(contexto, Base.metadata)


async def test_la_migracion_coincide_con_los_modelos(motor_pruebas):
    """Si alguien cambia un modelo sin crear la migración, esta prueba falla."""
    async with motor_pruebas.connect() as conexion:
        assert await conexion.run_sync(_diferencias) == []


def _columnas_por_tabla(conexion) -> dict[str, dict]:
    inspector = inspect(conexion)
    return {
        tabla: {c["name"]: c for c in inspector.get_columns(tabla)}
        for tabla in inspector.get_table_names()
        if tabla != "alembic_version"
    }


async def test_convenciones_de_las_18_tablas(motor_pruebas):
    async with motor_pruebas.connect() as conexion:
        tablas = await conexion.run_sync(_columnas_por_tabla)
        extension = await conexion.scalar(text("SELECT 1 FROM pg_extension WHERE extname='vector'"))

    assert len(tablas) == 18
    assert extension == 1
    for nombre, columnas in tablas.items():
        assert columnas.keys() >= CAMPOS_AUDITORIA, nombre
        assert str(columnas["created_at"]["type"]) == "TIMESTAMP"
        assert columnas["created_at"]["type"].timezone, nombre
    assert str(tablas["cuenta"]["saldo"]["type"]) == "NUMERIC(14, 2)"
    assert str(tablas["movimiento"]["monto"]["type"]) == "NUMERIC(14, 2)"


async def _cuenta_de_prueba(sesion) -> Cuenta:
    await sembrar(sesion)
    return await sesion.scalar(select(Cuenta).where(Cuenta.moneda == "PEN").limit(1))


async def test_saldo_negativo_se_rechaza(sesion):
    cuenta = await _cuenta_de_prueba(sesion)
    cuenta.saldo = Decimal("-0.01")
    with pytest.raises(IntegrityError, match="saldo_no_negativo"):
        await sesion.commit()


async def test_clave_de_idempotencia_unica(sesion):
    cuenta = await _cuenta_de_prueba(sesion)

    def nueva() -> Transferencia:
        return Transferencia(
            id_cuenta_origen=cuenta.id_cuenta,
            cci_destino="0" * 20,
            titular_destino="Ana",
            monto=Decimal("10.00"),
            moneda="PEN",
            clave_idempotencia="clave-repetida",
        )

    sesion.add(nueva())
    await sesion.commit()
    sesion.add(nueva())
    with pytest.raises(IntegrityError, match="clave_idempotencia"):
        await sesion.commit()


async def test_solo_un_modelo_activo(sesion):
    await sembrar(sesion)
    verde = await sesion.scalar(select(ModeloIA).where(ModeloIA.color == "verde"))
    verde.activo = True
    with pytest.raises(IntegrityError, match="uq_modelo_ia_un_activo"):
        await sesion.commit()


async def test_semilla_es_idempotente(sesion):
    assert await sembrar(sesion) == len(CLIENTES)
    assert await sembrar(sesion) == 0

    total_clientes = await sesion.scalar(select(func.count()).select_from(Cliente))
    total_movimientos = await sesion.scalar(select(func.count()).select_from(Movimiento))
    total_modelos = await sesion.scalar(select(func.count()).select_from(ModeloIA))
    assert total_clientes == len(CLIENTES)
    assert total_movimientos == len(CLIENTES) * MOVIMIENTOS_POR_CLIENTE
    assert total_modelos == 2


async def test_semilla_no_guarda_datos_sensibles_en_claro(sesion):
    await sembrar(sesion)
    carlos = await sesion.scalar(select(Cliente).where(Cliente.nombres == "Carlos"))
    assert CLIENTES[0].documento.encode() not in carlos.documento_cifrado
    assert descifrar(carlos.documento_cifrado) == CLIENTES[0].documento

    pan = numero_tarjeta(CLIENTES[0].prefijo_tarjeta)
    filas = (await sesion.execute(text("SELECT * FROM tarjeta"))).all()
    assert filas and all(pan not in str(fila) for fila in filas)
    tarjeta = await sesion.scalar(select(Tarjeta).where(Tarjeta.ultimos4 == pan[-4:]))
    assert tarjeta is not None and tarjeta.estado == "activa"


async def test_campos_de_auditoria_se_llenan_solos(sesion):
    await sembrar(sesion)
    cuenta = await sesion.scalar(select(Cuenta).limit(1))
    assert cuenta.created_at is not None and cuenta.created_at.tzinfo is not None
    assert cuenta.created_by == "semilla"
    assert cuenta.is_active is True
    assert isinstance(cuenta.id_cuenta, uuid.UUID)


async def test_cliente_local_entra_con_su_propia_clave(sesion):
    ejemplo = cargar_clientes_locales(ARCHIVO_LOCAL.with_name("clientes_locales.example.json"))
    assert await sembrar(sesion, CLIENTES + ejemplo) == len(CLIENTES) + 1

    cliente = await sesion.scalar(select(Cliente).where(Cliente.nombres == ejemplo[0].nombres))
    credencial = await sesion.scalar(
        select(Credencial).where(Credencial.id_cliente == cliente.id_cliente)
    )
    assert verificar_clave("654321", credencial.clave_hash)
    assert not verificar_clave(CLIENTES[0].clave, credencial.clave_hash)
