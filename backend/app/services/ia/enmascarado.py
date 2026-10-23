"""Enmascarado de datos personales en el servidor: capa 2 de la defensa en profundidad (RNF-02).

Versión con expresiones regulares (capa 4). En la capa 5 se agrega Presidio detrás de la misma
función `enmascarar`. Criterio: ante la duda, se enmascara. Un número largo que no pasa Luhn
también se oculta (como NUMERO): es preferible perder un dato a filtrarlo al modelo.

Los marcadores que ya vienen de la app (capa 1), como [TARJETA_1], se respetan: no contienen
dígitos que coincidan con estos patrones.
"""

import re
from dataclasses import dataclass, field

# Orden importante: lo más largo y específico primero, para no partir un CCI en un DNI.
PATRONES: list[tuple[str, re.Pattern[str]]] = [
    ("CORREO", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("CUENTA", re.compile(r"(?<![\d-])\d{3}-\d{8}-\d-\d{2}(?![\d-])")),
    ("CCI", re.compile(r"(?<![\d])(?:\d[ -]?){19}\d(?![\d])")),
    ("TARJETA", re.compile(r"(?<![\d])(?:\d[ -]?){12,18}\d(?![\d])")),
    ("TELEFONO", re.compile(r"(?<![\d+])(?:\+?51[ -]?)?9\d{2}[ -]?\d{3}[ -]?\d{3}(?![\d])")),
    ("DOCUMENTO", re.compile(r"(?<![\d])\d{8,12}(?![\d])")),
]


def pasa_luhn(digitos: str) -> bool:
    total = 0
    for i, caracter in enumerate(reversed(digitos)):
        digito = int(caracter)
        if i % 2 == 1:
            digito = digito * 2 - 9 if digito > 4 else digito * 2
        total += digito
    return total % 10 == 0


def _tipo_final(tipo: str, valor: str) -> str:
    if tipo == "TARJETA" and not pasa_luhn(re.sub(r"\D", "", valor)):
        return "NUMERO"
    if tipo == "DOCUMENTO":
        return "DNI" if len(valor) == 8 else "DOCUMENTO"
    return tipo


@dataclass
class TextoEnmascarado:
    texto: str
    # marcador → valor original. NUNCA se guarda, se registra en logs ni se envía al LLM.
    originales: dict[str, str] = field(default_factory=dict)


MARCADOR_EXISTENTE = re.compile(r"\[([A-Z]+)_(\d+)\]")


def _contadores_iniciales(texto: str) -> dict[str, int]:
    """Si la app ya envió [CCI_1], el próximo CCI que encuentre el servidor será [CCI_2]."""
    contadores: dict[str, int] = {}
    for tipo, numero in MARCADOR_EXISTENTE.findall(texto):
        contadores[tipo] = max(contadores.get(tipo, 0), int(numero))
    return contadores


def enmascarar(texto: str) -> TextoEnmascarado:
    resultado = TextoEnmascarado(texto)
    contadores = _contadores_iniciales(texto)
    por_valor: dict[str, str] = {}

    def reemplazar(tipo: str, coincidencia: re.Match[str]) -> str:
        valor = coincidencia.group(0)
        if valor in por_valor:
            return por_valor[valor]
        final = _tipo_final(tipo, valor)
        contadores[final] = contadores.get(final, 0) + 1
        marcador = f"[{final}_{contadores[final]}]"
        por_valor[valor] = marcador
        resultado.originales[marcador] = valor
        return marcador

    for tipo, patron in PATRONES:
        resultado.texto = patron.sub(lambda m, t=tipo: reemplazar(t, m), resultado.texto)
    return resultado
