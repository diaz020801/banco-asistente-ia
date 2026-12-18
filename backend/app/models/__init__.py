"""Importa todas las tablas para que Alembic y las relaciones las vean."""

from app.models.accion_pendiente import AccionPendiente
from app.models.asesor import Asesor
from app.models.base import Base
from app.models.bitacora_auditoria import BitacoraAuditoria
from app.models.cliente import Cliente
from app.models.conversacion import Conversacion
from app.models.credencial import Credencial
from app.models.cuenta import Cuenta
from app.models.derivacion import Derivacion
from app.models.desafio_biometrico import DesafioBiometrico
from app.models.dispositivo import Dispositivo
from app.models.documento_rag import DocumentoRAG
from app.models.fragmento_rag import FragmentoRAG
from app.models.mensaje import Mensaje
from app.models.modelo_ia import ModeloIA
from app.models.movimiento import Movimiento
from app.models.sesion import Sesion
from app.models.tarjeta import Tarjeta
from app.models.transferencia import Transferencia

__all__ = [
    "AccionPendiente",
    "Asesor",
    "Base",
    "BitacoraAuditoria",
    "Cliente",
    "Conversacion",
    "Credencial",
    "Cuenta",
    "Derivacion",
    "DesafioBiometrico",
    "Dispositivo",
    "DocumentoRAG",
    "FragmentoRAG",
    "Mensaje",
    "ModeloIA",
    "Movimiento",
    "Sesion",
    "Tarjeta",
    "Transferencia",
]
