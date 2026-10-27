from decimal import Decimal

import pytest

from app.services.ia.clasificador import (
    CONFIANZA_AMBIGUA,
    CONFIANZA_REGLA_RESUELTA,
    Clasificacion,
    clasificar,
    extraer_entidades,
    normalizar,
    por_reglas,
)
from app.services.ia.llm import LLMFalso


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("¿Cuánto TENGO?", "cuanto tengo"),
        ("blokea mi tarjta", "bloquea mi tarjeta"),
        ("kuanto hay", "cuanto hay"),
        ("sldo pls", "saldo pls"),
        ("ya me depositaron", "ya me depositaron"),  # no se "corrige" lo que ya es válido
        ("bloquea [TARJETA_1]", "bloquea [tarjeta_1]"),
    ],
)
def test_normalizar(texto, esperado):
    assert normalizar(texto) == esperado


@pytest.mark.parametrize(
    ("texto", "monto", "moneda"),
    [
        ("transfiere S/ 100 a [CCI_1]", "100.00", "PEN"),
        ("transfiere S/. 1,500.50", "1500.50", "PEN"),
        ("manda 30 lucas", "30.00", "PEN"),
        ("envia 15 dolares", "15.00", "USD"),
        ("transfiere $ 20", "20.00", "USD"),
        ("pasa 12,5 soles", "12.50", "PEN"),
        ("transfiere 1.200,00 soles", "1200.00", "PEN"),
        ("transfiere 1,200 soles", "1200.00", "PEN"),
        ("transfiere S/ 1.500", "1500.00", "PEN"),
        ("transfiere S/ 45.90 a [CCI_1]", "45.90", "PEN"),
        ("transfiere 2,500,000.00 soles", "2500000.00", "PEN"),
    ],
)
def test_montos(texto, monto, moneda):
    entidades = extraer_entidades(texto)
    assert entidades["monto"] == Decimal(monto)
    assert entidades["moneda"] == moneda


def test_monto_sin_moneda_y_otras_entidades():
    entidades = extraer_entidades("transfiere 60 a [CCI_1] y bloquea la terminada en 7890")
    assert entidades["monto"] == Decimal("60.00") and "moneda" not in entidades
    assert entidades["marcadores"] == ["[CCI_1]"]
    assert entidades["ultimos4"] == "7890"


def test_sin_monto_valido_no_hay_monto():
    assert "monto" not in extraer_entidades("transfiere 0 soles")
    assert "monto" not in extraer_entidades("transfiere todo a [CCI_1]")
    assert "monto" not in extraer_entidades("transfiere 1..2 soles")


def test_criticas_y_no_criticas():
    assert Clasificacion("transferir", 0.9).es_critica
    assert not Clasificacion("saludo", 0.9).es_critica


@pytest.mark.parametrize(
    ("texto", "intencion"),
    [
        ("cuanta plata tengo", "consultar_saldo"),
        ("mis movimientos", "consultar_movimientos"),
        ("transfiere 100 soles a [CCI_1]", "transferir"),
        ("se me perdió la tarjeta", "bloquear_tarjeta"),
        ("qué tasa tiene el plazo fijo", "consulta_producto"),
        ("hola", "saludo"),
        ("cuéntame un chiste", "fuera_de_dominio"),
    ],
)
def test_reglas(texto, intencion):
    resultado = por_reglas(texto)
    assert resultado.intencion == intencion and resultado.es_confiable


def test_palabra_de_producto_gana_salvo_que_haya_monto_o_destino():
    assert por_reglas("cuanto cobran por transferir").intencion == "consulta_producto"
    assert por_reglas("comision para transferir 100 soles a [CCI_1]").intencion == "transferir"


def test_dos_pedidos_se_atiende_el_primero():
    """Decisión del 24/10/2026 (versión 2): antes se derivaba; ahora se atiende el primer pedido.
    Es seguro: transferir o bloquear igual esperan la confirmación del cliente."""
    resultado = por_reglas("bloquea mi tarjeta y transfiere 100 soles a [CCI_1]")
    assert resultado.intencion == "bloquear_tarjeta"
    assert resultado.confianza == CONFIANZA_REGLA_RESUELTA and resultado.es_confiable
    assert por_reglas("saldo y movimientos").intencion == "consultar_saldo"
    assert por_reglas("¿Cuánto tengo? y después dime mis movimientos").intencion == (
        "consultar_saldo"
    )


def test_varias_criticas_en_la_misma_frase_sin_desempate_se_derivan():
    resultado = por_reglas("bloquear la transferencia")
    assert resultado.confianza == CONFIANZA_AMBIGUA and not resultado.es_confiable


@pytest.mark.parametrize(
    ("texto", "intencion"),
    [
        # Saludo al inicio + pedido: se clasifica el pedido, no el saludo.
        ("Hola, buenas tardes. Quiero ver mis últimos depósitos", "consultar_movimientos"),
        ("Buenas, mándale 60 soles a [CUENTA_1] porfa", "transferir"),
        ("holaaa 👋", "saludo"),
        ("muchas gracias por todo, que tenga buen día", "saludo"),
        # Negaciones: cuenta lo que SÍ pide.
        ("no quiero bloquearla todavía, solo ver qué cargos raros hay", "consultar_movimientos"),
        ("no quiero transferir nada, solo saber cuánto tengo", "consultar_saldo"),
        ("ya no quiero que funcione mi tarjeta", "bloquear_tarjeta"),
        # Dinero recibido o lo que ya hizo: es historial, no transferir.
        ("¿me llegó el yape de mi hermano?", "consultar_movimientos"),
        ("ver lo que transferí ayer", "consultar_movimientos"),
        ("mis últimas transferencias", "consultar_movimientos"),
        # Preguntas sobre cómo funciona algo: informativas aunque nombren una operación.
        ("¿cómo hago para bloquear una tarjeta si algún día la pierdo?", "consulta_producto"),
        ("¿se puede consultar el saldo por el app?", "consulta_producto"),
        ("cuánto se demora una transferencia a otro banco", "consulta_producto"),
        ("¿Cómo bloqueo mi tarjeta ahorita? me acaban de robar", "bloquear_tarjeta"),
        # Jerga, verbos con "le" y destino sin la palabra "transferir".
        ("cuántas lucas me quedan", "consultar_saldo"),
        ("me alcanza para pagar 300 soles?", "consultar_saldo"),
        ("pásale 30 a mi primo", "transferir"),
        ("devuélvele 35 a [CUENTA_1]", "transferir"),
        ("Es la [CCI_1], monto 1,800 soles", "transferir"),
        ("me arrancharon el celular y la tarjeta", "bloquear_tarjeta"),
        ("alguien está comprando con mi tarjeta", "bloquear_tarjeta"),
        # Lo que no es del banco aunque use sus palabras.
        ("quiero transferir unas fotos a la laptop", "fuera_de_dominio"),
        ("cómo se juega el sudoku", "fuera_de_dominio"),
        ("saldo de mi CTS", "consultar_saldo"),
    ],
)
def test_version_2_por_tipo_de_error(texto, intencion):
    resultado = por_reglas(texto)
    assert resultado is not None and resultado.intencion == intencion and resultado.es_confiable


@pytest.mark.parametrize(
    ("texto", "intencion"),
    [
        # Pérdida o fraude contado de otra forma; "se me cayó" ya no es dinero recibido.
        ("se me cayó la tarjeta en la combi", "bloquear_tarjeta"),
        ("mi plástico lo tiene otra persona", "bloquear_tarjeta"),
        ("siguen sacando plata con mi tarjeta", "bloquear_tarjeta"),
        ("pongan mi tarjeta en pausa", "bloquear_tarjeta"),
        # Suficiencia y total, dichos de otra forma.
        ("¿tengo para pagar la pensión?", "consultar_saldo"),
        ("¿mi cuenta tiene lo suficiente para el viaje?", "consultar_saldo"),
        ("dame el total de mi cuenta", "consultar_saldo"),
        # Dinero hacia mí: historial.
        ("¿ya terminaron de pagarme lo de la obra?", "consultar_movimientos"),
        ("¿se pagó la luz este mes?", "consultar_movimientos"),
        # Enviar a una persona.
        ("mandar a mi sobrino 40 soles", "transferir"),
        ("pagar a la señora de la pensión", "transferir"),
        # Preguntas informativas.
        ("¿qué hago para que mi tarjeta vuelva a funcionar?", "consulta_producto"),
        ("¿sirve la tarjeta para comprar por internet?", "consulta_producto"),
    ],
)
def test_version_3_por_tipo_de_error(texto, intencion):
    resultado = por_reglas(texto)
    assert resultado is not None and resultado.intencion == intencion and resultado.es_confiable


@pytest.mark.parametrize(
    ("texto", "intencion"),
    [
        # Frases de las pruebas en el celular (25/10/2026) que antes se derivaban o se confundían.
        ("Quiero que deposites", "transferir"),
        ("Quiero hacer una operación a otra cuenta", "transferir"),
        ("A qué hora korven me depositó 500 soles", "consultar_movimientos"),
        ("cuándo me depositaron mi sueldo", "consultar_movimientos"),
        ("Y antes de la transferencia cuanto tenía", "consultar_movimientos"),
        ("¿Qué sabes hacer?", "saludo"),
        ("¿En qué me puedes ayudar?", "saludo"),
        ("ayuda", "saludo"),
        # Lo que no debía cambiar.
        ("Puedes hacer movimientos ?", "consultar_movimientos"),
        ("a qué hora abren las agencias", "consulta_producto"),
        ("cuando me depositan la CTS", "consulta_producto"),
    ],
)
def test_pruebas_en_el_celular(texto, intencion):
    resultado = por_reglas(texto)
    assert resultado is not None and resultado.intencion == intencion and resultado.es_confiable


def test_prudencia_dos_operaciones_sin_pedido_explicito_se_derivan():
    """Una frase apunta a saldo y otra a transferir, y ninguna se pidió con 'quiero' o un
    imperativo: se deriva en vez de adivinar."""
    resultado = por_reglas("¿Cuánto tengo? Mañana le mando 100 a mi primo")
    assert resultado is not None and not resultado.es_confiable
    explicito = por_reglas("quiero saber mi saldo y después mándale 100 a [CUENTA_1]")
    assert explicito.intencion == "consultar_saldo" and explicito.es_confiable


def test_desbloquear_no_es_bloquear():
    resultado = por_reglas("desbloquea mi tarjeta")
    assert resultado is None or resultado.intencion != "bloquear_tarjeta"


async def test_si_las_reglas_no_deciden_pregunta_al_llm():
    llm = LLMFalso(clasificacion={"intencion": "consulta_producto", "confianza": 0.9})
    resultado = await clasificar("algo que ninguna regla entiende", llm)
    assert resultado == Clasificacion("consulta_producto", 0.9, {}, "llm")
    assert resultado.es_confiable
    assert llm.textos_recibidos() == ["algo que ninguna regla entiende"]


@pytest.mark.parametrize(
    "intencion", ["consultar_saldo", "consultar_movimientos", "transferir", "bloquear_tarjeta"]
)
async def test_el_llm_no_decide_intenciones_criticas(intencion):
    """Aunque diga confianza 1.0: lo crítico sin regla se deriva al asesor."""
    llm = LLMFalso(clasificacion={"intencion": intencion, "confianza": 1.0})
    resultado = await clasificar("tengo un problema raro con lo mio", llm)
    assert resultado.intencion == intencion and resultado.fuente == "llm"
    assert not resultado.es_confiable


async def test_las_reglas_no_llaman_al_llm():
    llm = LLMFalso()
    await clasificar("cuanto tengo", llm)
    assert llm.llamadas == []


@pytest.mark.parametrize(
    "salida",
    [
        {"intencion": "transferir_todo", "confianza": 0.99},
        {"intencion": "consultar_saldo", "confianza": 1.5},
        {"intencion": "consultar_saldo", "confianza": "mucha"},
        {},
    ],
)
async def test_json_invalido_del_llm_se_deriva(salida):
    resultado = await clasificar("texto raro", LLMFalso(clasificacion=salida))
    assert resultado.confianza == 0.0 and not resultado.es_confiable


async def test_el_llm_no_rebaja_un_mensaje_con_senales_criticas():
    """Si las reglas no deciden pero el mensaje habla del dinero o la tarjeta propios, el modelo no
    puede convertirlo en saludo o informativa con confianza alta: se deriva."""
    llm = LLMFalso(clasificacion={"intencion": "saludo", "confianza": 0.99})
    resultado = await clasificar("algo raro pasó con mi tarjeta", llm)
    assert not resultado.es_confiable and resultado.fuente == "llm"
    sin_senales = await clasificar("algo que ninguna regla entiende", llm)
    assert sin_senales.intencion == "saludo" and sin_senales.es_confiable


async def test_llm_con_confianza_baja_se_deriva():
    resultado = await clasificar("texto raro", LLMFalso())
    assert not resultado.es_confiable and resultado.fuente == "llm"
