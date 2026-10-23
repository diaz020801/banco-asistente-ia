from decimal import Decimal

import pytest

from app.services.ia.clasificador import (
    CONFIANZA_AMBIGUA,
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


def test_saldo_y_movimientos_juntos_se_resuelven_por_movimientos():
    resultado = por_reglas("saldo y movimientos")
    assert resultado.intencion == "consultar_movimientos" and resultado.es_confiable


def test_dos_operaciones_criticas_distintas_se_derivan():
    resultado = por_reglas("bloquea mi tarjeta y transfiere 100 soles a [CCI_1]")
    assert resultado.confianza == CONFIANZA_AMBIGUA and not resultado.es_confiable


def test_desbloquear_no_es_bloquear():
    assert por_reglas("desbloquea mi tarjeta") is None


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


async def test_llm_con_confianza_baja_se_deriva():
    resultado = await clasificar("texto raro", LLMFalso())
    assert not resultado.es_confiable and resultado.fuente == "llm"
