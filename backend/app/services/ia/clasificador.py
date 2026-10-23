"""Clasificador híbrido de intenciones (RNF-05).

1. Reglas para lo inequívoco ("bloquea mi tarjeta", "cuánta plata tengo", "transfiere S/ 100 a…").
2. Si las reglas no deciden, el LLM con salida JSON (temperatura 0 en Ollama, capa 6).
3. Confianza < 0.80 → derivación a un asesor humano.

Recibe SIEMPRE texto ya enmascarado. Las entidades sensibles llegan como marcadores ([CCI_1]).
"""

import difflib
import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Literal

from app.services.ia.llm import ModeloLenguaje

UMBRAL_CONFIANZA = 0.80
CONFIANZA_REGLA = 0.95
CONFIANZA_REGLA_RESUELTA = 0.85  # dos intenciones compatibles resueltas por prioridad
CONFIANZA_AMBIGUA = 0.60  # varias intenciones críticas a la vez: mejor derivar
CONFIANZA_CRITICA_LLM = 0.50  # tope para una crítica que solo vio el modelo: siempre se deriva

INTENCIONES_CRITICAS = frozenset(
    {"consultar_saldo", "consultar_movimientos", "transferir", "bloquear_tarjeta"}
)
INTENCIONES = INTENCIONES_CRITICAS | {"consulta_producto", "saludo", "fuera_de_dominio"}

Fuente = Literal["reglas", "llm"]


@dataclass(frozen=True)
class Clasificacion:
    intencion: str
    confianza: float
    entidades: dict[str, Any] = field(default_factory=dict)
    fuente: Fuente = "reglas"

    @property
    def es_confiable(self) -> bool:
        return self.confianza >= UMBRAL_CONFIANZA

    @property
    def es_critica(self) -> bool:
        return self.intencion in INTENCIONES_CRITICAS


# ---------------------------------------------------------------- normalización

# Palabras clave contra las que se corrigen faltas de ortografía ("tarjta", "trasferir").
VOCABULARIO = [
    "saldo", "tarjeta", "bloquear", "bloquea", "bloqueen", "bloqueo", "transferir", "transfiere",
    "transferencia", "transferencias", "movimientos", "movimiento", "cuenta", "dinero", "plata",
    "depositar", "deposito", "enviar", "envia", "mandar", "manda", "perdi", "extravie", "robaron",
    "tasa", "interes", "comision", "requisitos", "horario", "disponible", "historial", "cuanto",
    "cuanta", "tengo", "prestamo", "credito", "debito", "agencia", "ultimos", "ultimas",
]  # fmt: skip
MARCADOR = re.compile(r"\[(?:CCI|CUENTA|TARJETA|NUMERO|DNI|DOCUMENTO)_\d+\]", re.IGNORECASE)


def sin_tildes(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


# Faltas demasiado cortas para corregirlas por parecido.
ABREVIATURAS = {"sado": "saldo", "sldo": "saldo", "saldp": "saldo", "q": "que", "xq": "porque"}


def _corregir(palabra: str) -> str:
    if palabra in ABREVIATURAS:
        return ABREVIATURAS[palabra]
    # Una palabra que empieza con una clave ya es válida ("depositaron", "transferencias").
    if len(palabra) < 5 or any(palabra.startswith(v) for v in VOCABULARIO):
        return palabra
    parecidas = difflib.get_close_matches(palabra, VOCABULARIO, n=1, cutoff=0.84)
    return parecidas[0] if parecidas else palabra


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes ni signos, con faltas comunes corregidas. Los marcadores quedan
    como "[cci_1]"."""
    base = sin_tildes(texto.lower())
    base = re.sub(r"[^\w\s\[\]/$]", " ", base)
    base = re.sub(r"k(?=[ei])", "qu", base)  # "blokea" → "bloquea", "ke" → "que"
    base = re.sub(r"k(?=[aou])", "c", base)  # "kuanto" → "cuanto"
    return " ".join(_corregir(p) for p in base.split())


# ---------------------------------------------------------------- entidades

MONTO_ANTES = re.compile(r"(s/\.?|soles?|us\$|\$|usd|dolares?)\s*(\d[\d.,]*)")
MONTO_DESPUES = re.compile(r"(\d[\d.,]*)\s*(soles?|lucas?|dolares?|usd|mangos?)\b")
MONTO_SOLO = re.compile(r"\b(?:transfier\w*|envi\w*|manda\w*|pasa\w*|deposit\w*)\s+(\d[\d.,]*)")
ULTIMOS4 = re.compile(r"(?:termina\w*\s+en|terminacion|final(?:iza)?\s+en|\*{2,})\s*(\d{4})\b")
# 1500 · 1,500 · 1.500 · 1,500.50 · 1.500,50 · 12,5 · 45.90
NUMERO_VALIDO = re.compile(
    r"\d{1,3}(?:([.,])\d{3})?(?:\1\d{3})*(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
)
MONEDAS = {"s/": "PEN", "sol": "PEN", "luc": "PEN", "man": "PEN", "$": "USD", "us$": "USD"}


def _a_decimal(texto: str) -> Decimal | None:
    """'1,500.50', '1.500,50', '1,500', '1.500' y '12,5' → montos. El último separador seguido de
    3 dígitos es de miles (en dinero no hay 3 decimales)."""
    texto = texto.rstrip(".,")
    if not NUMERO_VALIDO.fullmatch(texto):
        return None
    ultimo = max(texto.rfind(","), texto.rfind("."))
    if ultimo >= 0:
        entero, decimales = texto[:ultimo], texto[ultimo + 1 :]
        entero = entero.replace(",", "").replace(".", "")
        texto = f"{entero}{decimales}" if len(decimales) == 3 else f"{entero}.{decimales}"
    valor = Decimal(texto).quantize(Decimal("0.01"))
    return valor if valor > 0 else None


def _moneda(simbolo: str) -> str:
    for prefijo, moneda in MONEDAS.items():
        if simbolo.startswith(prefijo):
            return moneda
    return "USD"  # dolares, usd


def extraer_entidades(texto: str) -> dict[str, Any]:
    original = sin_tildes(texto.lower())
    entidades: dict[str, Any] = {}
    if m := MONTO_ANTES.search(original):
        entidades["monto"], entidades["moneda"] = _a_decimal(m.group(2)), _moneda(m.group(1))
    elif m := MONTO_DESPUES.search(original):
        entidades["monto"], entidades["moneda"] = _a_decimal(m.group(1)), _moneda(m.group(2))
    elif m := MONTO_SOLO.search(original):
        entidades["monto"] = _a_decimal(m.group(1))
    if entidades.get("monto") is None:
        entidades.pop("monto", None)
        entidades.pop("moneda", None)
    if m := ULTIMOS4.search(original):
        entidades["ultimos4"] = m.group(1)
    marcadores = [m.upper() for m in MARCADOR.findall(texto)]
    if marcadores:
        entidades["marcadores"] = marcadores
    return entidades


# ---------------------------------------------------------------- reglas


def _r(*patrones: str) -> list[re.Pattern[str]]:
    return [re.compile(p) for p in patrones]


OBJETO_TARJETA = r"(tarjeta|debito|credito|visa|mastercard|\[tarjeta_\d+\])"
REGLAS: dict[str, list[re.Pattern[str]]] = {
    "bloquear_tarjeta": _r(
        r"\bbloque\w*",
        r"\b(congel\w*|suspend\w*|desactiv\w*|anul\w*|cancel\w*|inhabilit\w*)\b.*" + OBJETO_TARJETA,
        r"\b(perdi\w*|extravie|extravi\w*|robaron|robo|robada|hurt\w*|clonaron|clonada|"
        r"no encuentro|se me cayo|perdida|quitaron|me la quitaron)\b.*" + OBJETO_TARJETA,
        OBJETO_TARJETA + r".*\b(perdi\w*|extravi\w*|robaron|robada|clonada|robo)\b",
    ),
    "transferir": _r(
        r"\btransfier\w*|\btransferir\b|\btransferile\b|\btransfer\w*\s+(a|al|de)\b",
        r"\b(envi\w*|manda\w*|mand\w*|deposit\w*|pasa\w*|yape\w*|gira\w*)\b.*"
        r"(\d|\[(cci|cuenta)_\d+\]|plata|dinero|soles|dolares|lucas)",
        r"\b(hacer|haz|hazme|realiza\w*|efectua\w*) (una )?transferencia\b",
        r"\buna transferencia (a|al|de)\b",
    ),
    "consultar_movimientos": _r(
        r"\bmovimiento\w*",
        r"\bhistorial\b",
        r"\b(ultim\w*|recientes)\s+(\d+\s+)?(operaciones|compras|transacciones|transferencias|"
        r"consumos|pagos|cargos|abonos|depositos|gastos)",
        r"\b(en que|que) (he )?gast\w*",
        r"\bestado de cuenta\b",
        r"\b(me (depositaron|pagaron|abonaron)|ya (me )?llego (el|mi) (sueldo|pago|deposito))",
        r"\b(mis|ver) (compras|consumos|cargos|abonos|operaciones|transacciones|gastos)\b",
        r"\bque (compras|pagos|cargos|consumos|operaciones|gastos) (hice|tuve|realice|hubo)\b",
        r"\ben que se (fue|gasto) (mi )?(plata|dinero|sueldo)\b",
        r"\b(que|quien) me (cobraron|cobro|desconto|descontaron)\b",
    ),
    "consultar_saldo": _r(
        r"\bsaldos?\b",
        r"\bcuanto\w* (dinero|plata|tengo|me queda|hay|dispongo|tienes?)\b",
        r"\bcuanta (plata|dinero|lana)\b",
        r"\b(plata|dinero) (tengo|hay|me queda)\b",
        r"\b(tengo|hay) (plata|dinero|efectivo|fondos)\b",
        r"\bcuanto efectivo\b",
        r"\bdisponible\b",
        r"\b(mi )?balance\b",
        r"\bfondos\b",
    ),
    "consulta_producto": _r(
        r"\b(tasa|tasas|interes|intereses|tea|trea|tcea|comision\w*|requisit\w*|horario\w*|"
        r"agencia\w*|plazo fijo|cts|prestamo\w*|hipotecari\w*|seguro\w*|mantenimiento|"
        r"tipo de cambio|beneficio\w*|promocion\w*|limite|limites|rinde|rendimiento\w*|"
        r"ganaria|ganancia\w*)\b",
        r"\bcuanto (gano|ganaria|me dan|pagan)\b",
        r"\bcuanto (cobran|cuesta|me cobran|es la comision)\b",
        r"\bcomo (abro|abrir|solicito|saco|obtengo|pido)\b",
        r"\b(abrir|solicitar|sacar) (una|un) (cuenta|tarjeta|prestamo|credito)\b",
        r"\bque (es|son|significa)\b.*\b(cuenta|tarjeta|tea|trea|cci|plazo)\b",
    ),
    "fuera_de_dominio": _r(
        r"\b(clima|futbol|partido|chiste|receta|pelicula|cancion|musica|presidente|"
        r"elecciones|horoscopo|novia|novio|juego|tarea|traduce|poema)\b",
    ),
    "saludo": _r(
        r"^(hola|buenas|buenos dias|buenas tardes|buenas noches|hey|alo|gracias|muchas gracias|"
        r"chau|adios|ok|okey|listo|perfecto)\b",
    ),
}

# Si aparece una palabra de producto ("cuánto cobran por transferir 500 soles", "cuánto rinde un
# depósito de 1000 soles"), la pregunta es informativa, salvo que el cliente ya dé un DESTINO
# ([CCI_1], [CUENTA_1]): entonces quiere transferir de verdad. Un monto solo no basta.
PREFERIR_PRODUCTO_SOBRE = {"transferir", "consultar_saldo"}


def _resolver(coincidencias: set[str], entidades: dict[str, Any]) -> Clasificacion | None:
    if not coincidencias:
        return None
    criticas = coincidencias & INTENCIONES_CRITICAS
    if not criticas:
        orden = ("consulta_producto", "fuera_de_dominio", "saludo")
        intencion = next(i for i in orden if i in coincidencias)
        return Clasificacion(intencion, CONFIANZA_REGLA, entidades)
    if "consulta_producto" in coincidencias and criticas <= PREFERIR_PRODUCTO_SOBRE:
        quiere_operar = "marcadores" in entidades
        if not quiere_operar:
            return Clasificacion("consulta_producto", CONFIANZA_REGLA_RESUELTA, entidades)
    if len(criticas) == 1:
        return Clasificacion(criticas.pop(), CONFIANZA_REGLA, entidades)
    if criticas == {"consultar_saldo", "consultar_movimientos"}:
        return Clasificacion("consultar_movimientos", CONFIANZA_REGLA_RESUELTA, entidades)
    return Clasificacion(sorted(criticas)[0], CONFIANZA_AMBIGUA, entidades)


def por_reglas(texto: str) -> Clasificacion | None:
    normalizado = normalizar(texto)
    entidades = extraer_entidades(texto)
    coincidencias = {
        i for i, patrones in REGLAS.items() if any(p.search(normalizado) for p in patrones)
    }
    return _resolver(coincidencias, entidades)


def _desde_llm(salida: dict[str, Any], entidades: dict[str, Any]) -> Clasificacion:
    """Nunca se confía a ciegas en el JSON del modelo: intención desconocida o confianza inválida
    → confianza 0 (se deriva).

    Además, el modelo NO decide intenciones críticas (decisión del 23/10/2026): medido sin reglas,
    llama3.1:8b acertó 96,7 % y se equivocó con confianza 0,9-1,0, así que su confianza no sirve
    de filtro. Si dice saldo, movimientos, transferencia o bloqueo y las reglas no lo vieron, se
    deriva al asesor."""
    intencion = salida.get("intencion")
    try:
        confianza = float(salida.get("confianza", 0))
    except (TypeError, ValueError):
        confianza = 0.0
    if intencion not in INTENCIONES or not 0 <= confianza <= 1:
        return Clasificacion("fuera_de_dominio", 0.0, entidades, "llm")
    if intencion in INTENCIONES_CRITICAS:
        confianza = min(confianza, CONFIANZA_CRITICA_LLM)
    return Clasificacion(intencion, confianza, entidades, "llm")


async def clasificar(texto_enmascarado: str, llm: ModeloLenguaje) -> Clasificacion:
    if (resultado := por_reglas(texto_enmascarado)) is not None:
        return resultado
    salida = await llm.clasificar(texto_enmascarado)
    return _desde_llm(salida, extraer_entidades(texto_enmascarado))
