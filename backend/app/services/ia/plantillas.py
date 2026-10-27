"""Respuestas con plantilla y datos reales de PostgreSQL (nunca redactadas por el modelo).

Ayudan a RNF-01 (son instantáneas) y a RNF-05 (son exactas). Los montos se muestran con el
formato peruano habitual: S/ 4,850.75 y US$ 1,200.00.
"""

from decimal import Decimal

from app.schemas.cuentas import CuentaSalida, MovimientoSalida

SIMBOLO = {"PEN": "S/", "USD": "US$"}
PALABRAS_POR_FRAGMENTO = 4


def dinero(monto: Decimal, moneda: str) -> str:
    return f"{SIMBOLO[moneda]} {monto:,.2f}"


def trocear(texto: str) -> list[str]:
    """Parte la plantilla en fragmentos para enviarla por SSE como el texto del modelo."""
    palabras = texto.split(" ")
    return [
        (" " if i else "") + " ".join(palabras[i : i + PALABRAS_POR_FRAGMENTO])
        for i in range(0, len(palabras), PALABRAS_POR_FRAGMENTO)
    ]


def saldo(cuentas: list[CuentaSalida]) -> str:
    if not cuentas:
        return "No encontré cuentas activas a tu nombre."
    partes = [f"tu {c.nombre} tiene {dinero(c.saldo, c.moneda)}" for c in cuentas]
    return "Saldo disponible: " + "; ".join(partes) + "."


def movimientos(cuenta: CuentaSalida, lista: list[MovimientoSalida]) -> str:
    if not lista:
        return f"Tu {cuenta.nombre} no tiene movimientos recientes."
    lineas = [
        f"{m.fecha:%d/%m} {m.descripcion}: {'-' if m.tipo == 'cargo' else '+'}"
        f"{dinero(m.monto, cuenta.moneda)}"
        for m in lista
    ]
    return (
        f"Últimos movimientos de tu {cuenta.nombre}: "
        + "; ".join(lineas)
        + f". Saldo actual: {dinero(cuenta.saldo, cuenta.moneda)}."
    )


def bloqueo_preparado(ultimos4: str, tipo: str) -> str:
    accion = "bloqueo definitivo" if tipo == "bloqueada" else "bloqueo temporal"
    return (
        f"Preparé el {accion} de tu tarjeta terminada en {ultimos4}. "
        "Confírmalo con tu huella o tu código TOTP."
    )


def elegir_tarjeta(ultimos4: list[str]) -> str:
    opciones = ", ".join(f"la terminada en {u}" for u in ultimos4)
    return f"Tienes varias tarjetas activas: {opciones}. ¿Cuál quieres bloquear?"


def sin_tarjeta_activa() -> str:
    return "No encontré una tarjeta activa para bloquear."


def transferencia_preparada(
    monto: Decimal, moneda: str, titular: str, cuenta_origen: str, saldo_despues: Decimal
) -> str:
    return (
        f"Preparé una transferencia de {dinero(monto, moneda)} a {titular} desde tu "
        f"{cuenta_origen}. Tu saldo quedará en {dinero(saldo_despues, moneda)}. "
        "Confírmala con tu huella o tu código TOTP."
    )


def transferencia_faltan_datos(
    faltan: list[str], monto: Decimal | None = None, moneda: str = "PEN", con_destino: bool = False
) -> str:
    """Dice lo que ya anotó: el cliente puede mandar lo que falta en el mensaje siguiente."""
    anotado = [dinero(monto, moneda)] if monto else []
    anotado += ["la cuenta de destino"] if con_destino else []
    previo = f"Anoté {' y '.join(anotado)}. " if anotado else ""
    return f"{previo}Para preparar la transferencia necesito {' y '.join(faltan)}."


def transferencia_no_posible(motivo: str) -> str:
    return f"No puedo preparar esa transferencia: {motivo}."


def derivacion(asesor: str | None) -> str:
    quien = f"con {asesor}, " if asesor else "con un asesor, "
    return f"No estoy seguro de haber entendido. Te comunico {quien}que te ayudará enseguida."


def asesor_pedido(asesor: str | None) -> str:
    quien = f"con {asesor}" if asesor else "con un asesor"
    return f"Claro, te comunico {quien}. Sus respuestas aparecerán en esta conversación."


def conversacion_derivada() -> str:
    return "Un asesor está atendiendo esta conversación. En breve te responde."


def sin_informacion() -> str:
    return (
        'No tengo información oficial del banco sobre eso. Si quieres, escribe "asesor" y te '
        "comunico con una persona."
    )


def saludo() -> str:
    return (
        "¡Hola! Soy el asistente del Banco Amazónico. Puedo consultar tu saldo y movimientos, "
        "bloquear tu tarjeta, preparar transferencias y responder dudas sobre nuestros productos."
    )


def fuera_de_dominio() -> str:
    return (
        "Solo puedo ayudarte con temas del banco: saldo, movimientos, tarjetas, transferencias "
        "y productos."
    )
