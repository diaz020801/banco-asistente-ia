"""Enmascarado de datos personales en el servidor: capa 2 de la defensa en profundidad (RNF-02).

Dos motores cuyos hallazgos se UNEN (basta con que uno lo vea para que se oculte):
  1. Expresiones regulares: rápidas y deterministas.
  2. Microsoft Presidio + spaCy en español con reconocedores peruanos (`presidio_peru.py`).
     Se puede desactivar con ENMASCARADO_PRESIDIO=false (no recomendado).

Criterio: ante la duda, se enmascara. Un número largo que no pasa Luhn también se oculta (como
NUMERO): es preferible perder un dato a filtrarlo al modelo.

Los marcadores que ya vienen de la app (capa 1), como [TARJETA_1], se respetan y la numeración
continúa ([TARJETA_2]).
"""

import re
from dataclasses import dataclass, field

from app.config import get_settings
from app.services.ia.presidio_peru import Hallazgo, analizar

PATRONES: list[tuple[str, re.Pattern[str]]] = [
    ("CORREO", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("CUENTA", re.compile(r"(?<![\d-])\d{3}-\d{8}-\d-\d{2}(?![\d-])")),
    ("CCI", re.compile(r"(?<![\d])(?:\d[ .-]?){19}\d(?![\d])")),
    ("TARJETA", re.compile(r"(?<![\d])(?:\d[ .-]?){12,18}\d(?![\d])")),
    ("TELEFONO", re.compile(r"(?<![\d+])(?:\+?51[ .-]?)?9\d{2}[ .-]?\d{3}[ .-]?\d{3}(?![\d])")),
    ("DOCUMENTO", re.compile(r"(?<![\d])\d{8,12}(?![\d])")),
]
# Si dos hallazgos cubren exactamente el mismo tramo, gana el más específico.
PRIORIDAD = ["CORREO", "CUENTA", "CCI", "TARJETA", "TELEFONO", "DNI", "DOCUMENTO", "NUMERO"]
MARCADOR_EXISTENTE = re.compile(r"\[([A-Z]+)_(\d+)\]")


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


def _por_regex(texto: str) -> list[Hallazgo]:
    return [
        Hallazgo(_tipo_final(tipo, m.group(0)), m.start(), m.end())
        for tipo, patron in PATRONES
        for m in patron.finditer(texto)
    ]


def _sin_marcadores(texto: str, hallazgos: list[Hallazgo]) -> list[Hallazgo]:
    """Descarta lo que cae dentro de un marcador que ya venía de la app."""
    ocupados = [(m.start(), m.end()) for m in MARCADOR_EXISTENTE.finditer(texto)]
    return [h for h in hallazgos if not any(i <= h.inicio < f for i, f in ocupados)]


def _sin_solapamientos(hallazgos: list[Hallazgo]) -> list[Hallazgo]:
    """El tramo más largo gana; a igual tramo, el tipo más específico."""
    orden = sorted(
        hallazgos, key=lambda h: (-(h.fin - h.inicio), PRIORIDAD.index(h.tipo), h.inicio)
    )
    elegidos: list[Hallazgo] = []
    for h in orden:
        if all(h.fin <= e.inicio or h.inicio >= e.fin for e in elegidos):
            elegidos.append(h)
    return sorted(elegidos, key=lambda h: h.inicio)


def _contadores_iniciales(texto: str) -> dict[str, int]:
    contadores: dict[str, int] = {}
    for tipo, numero in MARCADOR_EXISTENTE.findall(texto):
        contadores[tipo] = max(contadores.get(tipo, 0), int(numero))
    return contadores


def hallazgos(texto: str, con_presidio: bool = True) -> list[Hallazgo]:
    encontrados = _por_regex(texto)
    if con_presidio and get_settings().enmascarado_presidio:
        encontrados += analizar(texto)
    return _sin_solapamientos(_sin_marcadores(texto, encontrados))


def enmascarar(texto: str, con_presidio: bool = True) -> TextoEnmascarado:
    """`con_presidio=False` solo para los logs: es la red de seguridad final, y los logs nunca
    llevan el texto del cliente (solo métricas e identificadores)."""
    resultado = TextoEnmascarado(texto)
    contadores = _contadores_iniciales(texto)
    por_valor: dict[str, str] = {}
    partes: list[str] = []
    cursor = 0
    for h in hallazgos(texto, con_presidio):
        valor = texto[h.inicio : h.fin]
        if valor not in por_valor:
            contadores[h.tipo] = contadores.get(h.tipo, 0) + 1
            por_valor[valor] = f"[{h.tipo}_{contadores[h.tipo]}]"
            resultado.originales[por_valor[valor]] = valor
        partes += [texto[cursor : h.inicio], por_valor[valor]]
        cursor = h.fin
    resultado.texto = "".join([*partes, texto[cursor:]])
    return resultado
