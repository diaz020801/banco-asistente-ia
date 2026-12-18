"""Reconocedores peruanos de Presidio y su combinación con las regex (RNF-02)."""

import time

import pytest

from app.services.ia import enmascarado
from app.services.ia.enmascarado import enmascarar
from app.services.ia.presidio_peru import analizar


@pytest.mark.parametrize(
    ("texto", "dato", "tipo"),
    [
        ("mi dni es 45.678.912", "45.678.912", "DNI"),
        ("documento 45 678 912 por favor", "45 678 912", "DNI"),
        ("la tarjeta 4557.8912.3456.7890 se perdió", "4557.8912.3456.7890", "TARJETA"),
        ("la 4557.8912.3456.7891 (no pasa Luhn)", "4557.8912.3456.7891", "NUMERO"),
        ("cci 002.193.11223344.012.012 de mi mamá", "002.193.11223344.012.012", "CCI"),
        ("llámame al +51 987-654-321", "+51 987-654-321", "TELEFONO"),
        ("mi celular 987.654.321", "987.654.321", "TELEFONO"),
    ],
)
def test_formatos_que_las_regex_solas_dejarian_pasar(texto, dato, tipo):
    resultado = enmascarar(texto)
    assert dato not in resultado.texto
    assert f"[{tipo}_1]" in resultado.texto
    assert resultado.originales[f"[{tipo}_1]"] == dato


def test_presidio_por_separado_encuentra_cada_tipo():
    texto = (
        "dni 45678912, cci 00219311223344012012, tarjeta 4557 8912 3456 7890, "
        "cuenta 193-45678912-0-35, correo ana@example.com, celular 987654321"
    )
    assert {h.tipo for h in analizar(texto)} == {
        "DNI", "CCI", "TARJETA", "CUENTA", "CORREO", "TELEFONO",
    }  # fmt: skip


@pytest.mark.parametrize(
    "texto",
    [
        "transfiere S/ 1,500.50 a [CCI_1]",
        "¿qué tasa paga el plazo fijo a 360 días?",
        "págame en 3 cuotas de 120 soles el 25/10/2026",
        "bloquea la tarjeta terminada en 7890",
        "Plaza Vea me cobró 45.90 ayer",
        "transfiere a Ana Rojas Torres",  # nombres: fuera del alcance de RNF-02 (decisión 23/10)
    ],
)
def test_lo_que_no_es_dato_personal_no_se_toca(texto):
    assert enmascarar(texto).texto == texto


def test_regex_y_presidio_se_combinan_sin_partir_datos():
    texto = "de [CCI_1] a 002 193 11223344 012 012, mi dni 45.678.912 y otra vez 45.678.912"
    resultado = enmascarar(texto)
    assert resultado.texto == "de [CCI_1] a [CCI_2], mi dni [DNI_1] y otra vez [DNI_1]"


def test_sin_presidio_quedan_solo_las_regex(monkeypatch):
    class Ajustes:
        enmascarado_presidio = False

    monkeypatch.setattr(enmascarado, "get_settings", lambda: Ajustes())
    assert "45.678.912" in enmascarar("mi dni es 45.678.912").texto  # solo Presidio lo ve
    assert "[DNI_1]" in enmascarar("mi dni es 45678912").texto


def test_tiempo_por_mensaje():
    """Paso extra antes del primer fragmento (RNF-01): debe ser de milisegundos."""
    enmascarar("calentar el modelo de spaCy")
    texto = "hola, mi dni es 45678912 y quiero saber qué requisitos piden para un préstamo"
    inicio = time.perf_counter()
    for _ in range(20):
        enmascarar(texto)
    promedio_ms = (time.perf_counter() - inicio) / 20 * 1000
    print(f"\nEnmascarado con Presidio: {promedio_ms:.1f} ms por mensaje")  # noqa: T201
    assert promedio_ms < 100
