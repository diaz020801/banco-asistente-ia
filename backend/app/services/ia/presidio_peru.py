"""Microsoft Presidio con spaCy en español y reconocedores peruanos (RNF-02, B2-03).

Segundo motor del enmascarado del servidor (el primero son las expresiones regulares de
`enmascarado.py`). Aporta formatos que la app o las regex pueden dejar pasar (con puntos o
espacios: "45.678.912", "4557.8912.3456.7890", "+51 987-654-321") y puntaje por contexto
("mi dni es…").

Alcance (decidido el 23/10/2026): DNI, CCI, tarjeta, cuenta, correo y teléfono. Los nombres de
personas NO se enmascaran: no están en RNF-02 y el NER de spaCy en mensajes cortos da falsos
positivos ("Plaza Vea", "Cuenta Simple").

El motor se carga una sola vez (spaCy tarda ~1-2 s en cargar).
"""

from dataclasses import dataclass
from functools import lru_cache

from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerRegistry
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import EmailRecognizer

IDIOMA = "es"
MODELO_SPACY = "es_core_news_md"
UMBRAL = 0.3  # bajo a propósito: ante la duda, se enmascara
SEP = r"[ .\-]?"

# Entidad de Presidio → tipo del marcador ([DNI_1], [CCI_1]…)
TIPOS = {
    "PE_DNI": "DNI",
    "PE_CCI": "CCI",
    "CREDIT_CARD": "TARJETA",
    "PE_CUENTA": "CUENTA",
    "PE_TELEFONO": "TELEFONO",
    "EMAIL_ADDRESS": "CORREO",
}


def _reconocedor(entidad: str, nombre: str, regex: str, puntaje: float, contexto: list[str]):
    return PatternRecognizer(
        supported_entity=entidad,
        supported_language=IDIOMA,
        patterns=[Pattern(nombre, regex, puntaje)],
        context=contexto,
    )


RECONOCEDORES_PERUANOS = [
    _reconocedor(
        "PE_DNI",
        "dni_8_digitos",
        rf"(?<![\d.\-])\d{{2}}{SEP}\d{{3}}{SEP}\d{{3}}(?![\d.\-]\d)",
        0.4,
        ["dni", "documento", "identidad", "doc", "nro", "numero"],
    ),
    _reconocedor(
        "PE_CCI",
        "cci_20_digitos",
        rf"(?<!\d)(?:\d{SEP}){{19}}\d(?!\d)",
        0.6,
        ["cci", "interbancaria", "interbancario", "cuenta", "destino"],
    ),
    _reconocedor(
        "PE_CUENTA",
        "cuenta_banco_amazonico",
        r"(?<![\d-])\d{3}-\d{8}-\d-\d{2}(?![\d-])",
        0.9,
        ["cuenta", "ahorro", "ahorros", "corriente"],
    ),
    _reconocedor(
        "PE_TELEFONO",
        "celular_peru",
        rf"(?<![\d+])(?:\+?51{SEP})?9\d{{2}}{SEP}\d{{3}}{SEP}\d{{3}}(?!\d)",
        0.6,
        ["celular", "telefono", "teléfono", "movil", "llamame", "whatsapp"],
    ),
]


class TarjetaPeruRecognizer(PatternRecognizer):
    """Tarjeta de 13 a 19 dígitos con espacios, guiones O PUNTOS, validada con Luhn.

    El CreditCardRecognizer de Presidio no acepta puntos ("4557.8912.3456.7890"): lo detectó la
    prueba del 23/10/2026.
    """

    def __init__(self) -> None:
        super().__init__(
            supported_entity="CREDIT_CARD",
            supported_language=IDIOMA,
            name="TarjetaPeruRecognizer",
            patterns=[Pattern("tarjeta", rf"(?<!\d)(?:\d{SEP}){{12,18}}\d(?!\d)", 0.5)],
            context=["tarjeta", "credito", "debito", "visa", "mastercard"],
        )

    def validate_result(self, pattern_text: str) -> bool:
        digitos = "".join(c for c in pattern_text if c.isdigit())
        total = 0
        for i, caracter in enumerate(reversed(digitos)):
            digito = int(caracter) * (2 if i % 2 else 1)
            total += digito - 9 if digito > 9 else digito
        return total % 10 == 0


@dataclass(frozen=True)
class Hallazgo:
    tipo: str
    inicio: int
    fin: int


@lru_cache
def motor() -> AnalyzerEngine:
    nlp = NlpEngineProvider(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": IDIOMA, "model_name": MODELO_SPACY}],
        }
    ).create_engine()
    registro = RecognizerRegistry(supported_languages=[IDIOMA])
    registro.add_recognizer(EmailRecognizer(supported_language=IDIOMA))
    registro.add_recognizer(TarjetaPeruRecognizer())
    for reconocedor in RECONOCEDORES_PERUANOS:
        registro.add_recognizer(reconocedor)
    return AnalyzerEngine(registry=registro, nlp_engine=nlp, supported_languages=[IDIOMA])


def analizar(texto: str) -> list[Hallazgo]:
    resultados = motor().analyze(
        text=texto, language=IDIOMA, entities=list(TIPOS), score_threshold=UMBRAL
    )
    return [Hallazgo(TIPOS[r.entity_type], r.start, r.end) for r in resultados]
