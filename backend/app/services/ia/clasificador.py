"""Clasificador híbrido de intenciones (RNF-05).

1. Reglas para lo inequívoco ("bloquea mi tarjeta", "cuánta plata tengo", "transfiere S/ 100 a…").
2. Si las reglas no deciden, el LLM con salida JSON (temperatura 0 en Ollama, capa 6).
3. Confianza < 0.80 → derivación a un asesor humano.

Recibe SIEMPRE texto ya enmascarado. Las entidades sensibles llegan como marcadores ([CCI_1]).

Versión 2 (24/10/2026), tras la primera medición independiente (93,0 %): el mensaje se parte en
cláusulas y se clasifica primero la que PIDE algo ("quiero…", "dime…", preguntas, imperativos);
se ignora lo negado ("no quiero bloquearla…"), los saludos de cortesía al inicio y el contexto
narrativo. Dos pedidos en un mensaje → el primero. Ver qa/dataset/README.md.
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
CONFIANZA_AMBIGUA = 0.60  # varias intenciones críticas en la misma frase: mejor derivar
CONFIANZA_PRUDENTE = 0.75  # crítica que no salió de un pedido directo: se deriva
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
    "tasa", "interes", "comision", "requisitos", "horario", "disponible", "cuanto",
    "cuanta", "tengo", "prestamo", "credito", "debito", "agencia", "ultimos", "ultimas",
    # Formas válidas que el corrector no debe "arreglar" hacia otra palabra parecida.
    "transferi", "presto", "preste", "prestar", "prestame", "gaste", "pague", "mande", "envie",
]  # fmt: skip
MARCADOR = re.compile(r"\[(?:CCI|CUENTA|TARJETA|NUMERO|DNI|DOCUMENTO)_\d+\]", re.IGNORECASE)


def sin_tildes(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


# Faltas y abreviaturas demasiado cortas para corregirlas por parecido.
ABREVIATURAS = {
    "sado": "saldo", "sldo": "saldo", "saldp": "saldo", "q": "que", "k": "que", "xq": "porque",
    "tng": "tengo", "tngo": "tengo", "pa": "para", "e": "he", "echo": "hecho", "qeda": "queda",
    "callo": "cayo", "nesesito": "necesito", "acer": "hacer", "ay": "hay", "cta": "cuenta",
    "x": "por", "d": "de", "dnd": "donde", "celu": "celular", "trasferencia": "transferencia",
    "transferensia": "transferencia", "tranferencia": "transferencia", "i": "y",
}  # fmt: skip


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
    base = re.sub(r"([a-z])\1{2,}", r"\1", base)  # "holaaa" → "hola", "graciassss" → "gracias"
    base = re.sub(r"(?<!c)k(?=[ei])", "qu", base)  # "blokea" → "bloquea", "ke" → "que"
    base = re.sub(r"(?<!c)k(?=[aou])", "c", base)  # "kuanto" → "cuanto" (no "hackearon")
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


def a_decimal(texto: str) -> Decimal | None:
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
        entidades["monto"], entidades["moneda"] = a_decimal(m.group(2)), _moneda(m.group(1))
    elif m := MONTO_DESPUES.search(original):
        entidades["monto"], entidades["moneda"] = a_decimal(m.group(1)), _moneda(m.group(2))
    elif m := MONTO_SOLO.search(original):
        entidades["monto"] = a_decimal(m.group(1))
    if entidades.get("monto") is None:
        entidades.pop("monto", None)
        entidades.pop("moneda", None)
    if m := ULTIMOS4.search(original):
        entidades["ultimos4"] = m.group(1)
    marcadores = [m.upper() for m in MARCADOR.findall(texto)]
    if marcadores:
        entidades["marcadores"] = marcadores
    return entidades


# ---------------------------------------------------------------- reglas por intención


def _r(*patrones: str) -> list[re.Pattern[str]]:
    return [re.compile(p) for p in patrones]


def _coincide(patrones: list[re.Pattern[str]], texto: str) -> bool:
    return any(p.search(texto) for p in patrones)


TARJETA = r"(tarjeta\w*|plastico|debito|credito|visa|mastercard|\[tarjeta_\d+\])"
ROBO = (
    r"(robaron|robo|robada|robado|roban|clonaron|clonada|clonado|hackearon|hackeada|hackeado|"
    r"chorearon|choreado|choreada|arrancharon|asaltaron|asaltado|tumbaron|estafaron|estafado|"
    r"robar)"
)
DESTINO = r"\[(cci|cuenta)_\d+\]|\b(cuenta|cci) \[numero_\d+\]"
ENVIAR = r"(pasa|manda|envia|deposita|yapea|transfiere|paga|devuelve|abona|cancela|da|pon|gira)"
DINERO = r"(\b\d|plata|platita|dinero|soles|dolares|lucas|cocos|mangos|billete|lana|monto)"

REGLAS: dict[str, list[re.Pattern[str]]] = {
    "bloquear_tarjeta": _r(
        r"\bbloque\w*",
        r"\b(congel\w*|suspend\w*|desactiv\w*|anul\w*|cancel\w*|inhabilit\w*|apag\w*|corten|"
        r"cortala|corta|cierra\w*|cierren|cerrar)\b.*" + TARJETA,
        r"\b(perdi\w*|extravi\w*|hurt\w*|no encuentro|busco|se me cayo|se cayo|desaparecio|olvide|"
        r"deje|me sacaron|quitaron|me la quitaron|" + ROBO + r")\b.*" + TARJETA,
        TARJETA
        + r".*\b(perdi\w*|extravi\w*|se quedo|ya no esta|no esta|desaparecio|y nada|"
        + ROBO
        + r")\b",
        r"^(me )?(han )?(la |lo )?" + ROBO + r"\b",
        r"\bme (han )?(la |lo )?" + ROBO + r"\b",
        r"\b(perdi|se me perdio|extravie) (la|mi) (billetera|cartera|bolso|mochila)\b",
        r"^(la|lo) perdi\b",
        TARJETA + r".*\b(deje de funcionar|sin funcionar|no funcione|nadie (mas )?(la )?(pueda|use)"
        r"|no (pase|pasen)|no la (puedan|pueda) usar|no se pueda usar)\b",
        r"\b(deje de funcionar|sin funcionar|que nadie (mas )?pueda usar|no pase ninguna|"
        r"no quiero que (funcione|la usen|se use))\b.*" + TARJETA,
        r"\b(no reconozco|no hice|no he hecho|no realice)\b.*\b(compra|cargo|consumo|retiro|cobro)",
        r"\b(compra|cargo|consumo|retiro|cobro)\w* .*\b(no reconozco|no hice|no he hecho)\b",
        r"\b(alguien|estan|esta) (esta |estan )?(usando|comprando|sacando|gastando)\b.*" + TARJETA,
        r"\bme estan sacando (plata|dinero)\b",
        r"\bdatos de (la|mi) tarjeta\b",
        r"\bcongel\w*|\b(pausa|inactiv\w*|comprometid\w*)\b.*" + TARJETA,
        TARJETA + r".*\b(pausa|inactiv\w*|comprometid\w*|desaparecid\w*|volo|se (me )?fue|iba ahi|"
        r"se (me )?(cayo|salio)|"
        r"(la|lo) tiene (otra persona|alguien)|en manos de|no soy yo)\b",
        r"\b(desaparecid\w*|se (me )?fue|se (me )?(cayo|salio)|volo)\b.*" + TARJETA,
        r"\b(se llevaron|me vaciaron|me (la |lo )?quitaron) (mi |la |el )?(billetera|bolso|cartera|"
        r"mochila|tarjeta)\b",
        r"^(la|lo) deje\b.*\b(desaparecio|ya no esta|no esta)\b",
        r"\b(alguien|otra persona|siguen|estan|un ladron)\b.*\b(usa\w*|compra\w*|hace compras|"
        r"saca\w*|gasta\w*|rob\w*|tiene)\b.*" + TARJETA,
        r"\b(nadie|no se pueda|no puedan)\b.*\b(us\w*|compr\w*|sac\w*)\b.*" + TARJETA,
        r"\bme estan robando\b",
        r"\b(cargos|compras|cobros|consumos|movimientos) (rar[oa]s|extran[oa]s|sospechos[oa]s)\b",
    ),
    "transferir": _r(
        r"\btra?n?sfi?er\w*",
        r"\btraspas\w*|\btraslad\w*",
        r"\b" + ENVIAR + r"(le|les|selo|sela)\b",
        r"\b(pasar|mandar|enviar|depositar|yapear|transferir|pagar|devolver|abonar)(le|les)\b",
        r"\b(envi\w*|mand\w*|deposit\w*|pasa|pasar|pase|yape\w*|gira\w*|pag\w*|devolv\w*|abon\w*|"
        r"sald[ae])\b.*(" + DESTINO + r"|" + DINERO + r")",
        DINERO + r".*(" + DESTINO + r")",
        r"(" + DESTINO + r").*\b(\d|monto)",
        r"\b(a|al|para|en) .{0,30}(" + DESTINO + r")",
        r"\bque\b.*\ble (llegue\w*|caiga\w*)\b",
        r"\b(mandar|manda|enviar|envia|pasar|pasa|depositar|deposita|yapear|yapea|pagar|paga|"
        r"transferir)\b (\w+ )?(a|al|para) (mi|mis|su|sus|el|la|al|los|las)\b",
        r"^(la )?(plata|dinero|platita) (para|pa) (mi|mis|el|la|su)\b",
        r"\b(otra vez|de nuevo|lo mismo)\b.*\ba (mi|mis|su|el|la)\b",
        r"\b(reciba|tenga)\b.*(en su cuenta|" + DESTINO + r")",
        r"\b(hacer|haz|hazme|realiza\w*|efectua\w*|nueva|nuevo) (una |un |el )?"
        r"(transferencia|deposito|pago|yapeo)\b",
        r"\b(yapear|yapea|depositar|deposita) (a|al|para)\b",
        # Pruebas en el celular (25/10/2026): "quiero que deposites", "una operación a otra cuenta".
        r"\bque (le |les )?(deposites|transfieras|envies|mandes|pases|yapees|abones)\b",
        r"\b(operacion|envio|transaccion) (a|para|hacia) (otra|una|la|mi|su) cuenta\b",
    ),
    "consultar_movimientos": _r(
        r"\bmovimiento\w*|\bmovidas\b",
        r"\bhistorial\b",
        r"\bcuanto (tenia|tuve|habia)\b",  # el saldo de antes está en los movimientos
        r"\b(ultim\w*|recientes)\s+(\d+\s+)?(operaciones|compras|transacciones|transferencias|"
        r"consumos|pagos|cargos|abonos|depositos|gastos|retiros)",
        r"\b(en que|que) (he )?gast\w*",
        r"\bestado de cuenta\b",
        r"\b(compras|cargos|cobros|retiros|depositos|abonos|pagos|gastos|operaciones|"
        r"transacciones|consumos|ingresos|egresos)\b",
        r"\b(ese|este|esa|esta|ultimo|ultima) (cargo|cobro|deposito|retiro|pago|abono|consumo|"
        r"compra)\b",
        r"\b(cargo|cobro|deposito|retiro|consumo|abono|pago)s? de (\w+ ){0,2}(anoche|ayer|hoy|"
        r"esta semana|este mes|la semana pasada)\b",
        r"\b(busca|buscar|encuentra|ubica)\b.*\b(abono|deposito|cargo|cobro|pago|transferencia|"
        r"movimiento)\w*",
        r"\bdescuentos\b",
        r"\bque (se movio|salio|entro|fue (ese|eso|lo))\b",
        r"\bultima vez que\b|\bdetall\w*\b|\bentro y salio\b",
        r"\ben que se (me )?(fue|gasto)\b|\bque tanto\b",
        r"\b(que|quien) me (cobraron|cobro|desconto|descontaron)\b",
        r"\bse (cobro|desconto|descontaron|debito|registro|ha registrado|pago|cargo)\b",
    ),
    "consultar_saldo": _r(
        r"\bsald(o|os|ito|azo)\b",
        r"\bcuant[oa]s?\b(\s+\w+){0,3}?\s+(tengo|tenemos|me queda\w*|me qued\w*|queda|quedo|"
        r"quedaria|llevo|llevamos|ando|cuento|dispongo|suman|he ahorrado|ahorre|junte|juntado|"
        r"tienes?)\b",
        r"\bcuant\w* (dinero|plata|hay)\b",
        r"\bcuanta (plata|platita|dinero|lana)\b",
        r"\b(plata|dinero) (tengo|hay|me queda)\b",
        r"\b(tengo|hay) (plata|dinero|efectivo|fondos)\b",
        r"\bcuanto efectivo\b|\bdisponible\b|\b(mi )?balance\b|\bfondos\b",
        r"\b(con|en) cuanto (quedo|quede|ando|cuento|estoy)\b",
        r"\bme alcanza\b|\balcanza para\b|\btengo (suficiente|mas de|menos de|al menos)\b",
        r"\bestoy en (rojo|cero)\b|\b(esta|queda) vacia\b|\besta con plata\b|\bme queda algo\b",
        r"\b(el )?(monto|total) (que tengo|de mi cuenta|en mi cuenta|que hay)\b",
        r"\bque tengo en (la|mi) cuenta\b|\bmis ahorros\b|\bllego a (los |las )?\d",
        r"\bcomo (esta|va|anda) (mi|mis) (cuenta|saldo|plata|ahorros)\b",
        r"\bcuanto puedo (gastar|sacar|retirar|usar)\b|\bquedarme en cero\b",
        r"\b(ver|dime|muestra\w*|consultar?|saber) (mi|mis) (dinero|plata|platita|ahorros|"
        r"fondos)\b",
        r"\blo que (tengo|hay|me queda)\b(?! que)|\b(dime|ver|saber) (que|cuanto) tengo\b",
        r"\bcuanto (suma|tiene|hay en|he logrado|e logrado|he guardado|llevo guardado|billete)\b",
        r"\b(tengo|hay|tiene) (para|lo suficiente|suficiente|al menos|mas de|eso|esa cantidad|ese "
        r"monto)\b",
        r"\bme sobra\w*\b|\b(plata|dinero) sigue ahi\b|\bque tanto (dinero|plata)\b",
        r"\b(dame|dime|cual es) (el )?(total|monto)\b",
    ),
    "consulta_producto": _r(
        r"\b(tasa|tasas|interes|intereses|tea|trea|tcea|comision\w*|requisit\w*|horario\w*|"
        r"agencia\w*|plazo fijo|cts|prestamo\w*|hipotecari\w*|seguro\w*|mantenimiento|"
        r"tipo de cambio|beneficio\w*|promocion\w*|limite|limites|rinde|rendimiento\w*|"
        r"ganaria|ganancia\w*|membresia|remesa\w*|creditos|credito (hipotecario|personal|"
        r"vehicular|para)|gana\w* algo)\b",
        r"\bcuanto (gano|ganaria|me dan|pagan)\b",
        r"\b(abrir|solicitar|sacar) (una|un) (cuenta|tarjeta|prestamo|credito)\b|^abrir cuenta",
        r"\bque (es|son|significa)\b.*\b(cuenta|tarjeta|tea|trea|cci|plazo)\b",
    ),
    "fuera_de_dominio": _r(
        r"\b(clima|llover|lluvia|futbol|partido|juega|chiste|gracioso|receta|pelicula|serie|"
        r"cancion|musica|presidente|elecciones|horoscopo|novia|novio|enamorad\w*|aniversario|"
        r"juego|sudoku|tarea|traduce|poema|capital de|triangulo|matematica\w*|fraccion\w*|"
        r"robot|gato|perro|mascota|mosquito\w*|aves|modo avion|resumen de|aburrido|pasaje|"
        r"conquisto)\b",
    ),
}

# Preguntas sobre cómo funciona algo: son informativas aunque nombren una operación ("¿cuánto
# cuesta transferir?", "¿cómo hago para bloquear una tarjeta si la pierdo?"). "Se puede/puedo"
# pregunta por una posibilidad; "me puede" pide algo al asistente y no entra aquí.
PREGUNTA_INFORMATIVA = _r(
    r"^(y )?(como(?! (esta|va|anda) mi)|donde|cuando(?! fue)|por que|pa que|para que|que pasa|"
    r"que necesito|que requisitos|"
    r"que documentos|se puede|es posible|hay (algun|alguna|que)|a que hora|hasta que hora|"
    r"a cuanto esta|sirve|funciona|(ustedes|el banco) (tiene|tienen|cobra|cobran|da|dan|ofrece\w*|"
    r"presta\w*|atiende\w*|abre\w*))\b",
    r"^(y )?(se )?puedo? (\w+ ){0,8}?(en|por|desde|sin) (el |la )?(app|aplicacion|cajero|agencia|"
    r"celular|web|internet|banca|extranjero|dni|tarjeta)\b",
    r"\b(que pasa si|se puede|es posible|hay que pagar|tiene (algun )?costo|es gratis|"
    r"cuanto (cuesta|cobran|me cobran|demora|tarda|se demora|es la comision)|(a|hasta) que hora|"
    r"atiende\w*|abren|monto maximo|lo maximo|el maximo|diferencia entre|como funciona|"
    r"me sale a cuenta|clave de internet|olvido la clave|recupero mi clave|"
    r"(hay|tienen) (cajero|agente|agencia)\w*|se (procesan|demoran|tardan|acreditan)|"
    r"vuelva a funcionar|reactiv\w*|desbloque\w*|hay que (pedir\w*|pagar|hacer|ir))\b",
)
# Dinero que el cliente RECIBIÓ o lo que ya hizo: es ver movimientos, no transferir.
RECIBIDO_O_HISTORIAL = _r(
    r"\bme (devolvio|devolvieron|pago|pagaron|mando|mandaron|envio|enviaron|transfirio|"
    r"transfirieron|deposito|depositaron|yapeo|yapearon|abono|abonaron|debian|hicieron|hizo|"
    r"cobraron|cobro|descontaron|desconto)\b",
    r"\bme (estan|han) (descontando|cobrando|descontado|cobrado)\b",
    r"\b(pagarme|depositarme|transferirme|mandarme|enviarme|devolverme|yapearme|abonarme)\b",
    r"\b(entro|entraron|ingreso|ingresaron|llego|llegaron|cayo|cayeron|acreditaron|salio|"
    r"salieron)\b(?! a\b)",
    r"\b(gaste|he gastado|compre|he comprado|pague|he pagado|saque|he sacado|retire|"
    r"he retirado|transferi|he transferido|mande|he mandado|envie|he enviado|deposite|"
    r"he depositado|he hecho)\b",
)
CUANDO_FUE = re.compile(r"^(y )?(a que hora|cuando|que dia|en que fecha)\b")
# "¿Qué sabes hacer?": el saludo ya lista lo que hace el asistente.
CAPACIDADES = re.compile(
    r"^(y )?(que|cuales|en que) (\w+ ){0,2}?(sabes|puedes|podes|haces|ofreces)"
    r"( hacer| ayudar\w*)?$|^(ayuda|menu|opciones)$|\bpara que (sirves|eres)\b|"
    r"\bque (funciones|opciones|servicios) (tienes|ofreces)\b|\bcomo (me )?(puedes ayudar|ayudas)\b"
)
NO_ES_DINERO = _r(
    r"\b(whatsapp|facebook|instagram|tiktok|fotos|archivos|videos|contactos|chip|megas|recarga\w*|"
    r"carretera|transito|trafico|excel|compu|computadora|quechua|idioma|traduc\w*)\b"
)
VER = re.compile(r"\b(ver|muestra\w*|mostrar|revisa\w*|detall\w*|cuales)\b")
URGENTE_O_PROPIA = re.compile(r"\b(mi|mis) tarjeta|\b(ahorita|ahora|ya|urgente|rapido|al toque)\b")
# Una palabra de producto ("¿cuánto cobran por transferir?", "tasas para depósitos a plazo") hace
# informativa la frase, salvo que haya un destino de cuenta o hable de SU producto ("mi CTS").
PREFERIR_PRODUCTO_SOBRE = {"transferir", "consultar_saldo", "consultar_movimientos"}
PRODUCTO_PROPIO = re.compile(r"\b(mi|mis|de mi) (cts|plazo fijo|prestamo|credito|deposito)\b")
SENAL_PROPIA = re.compile(
    r"\b(mi|mis|me)\b.*\b(tarjeta\w*|cuenta|plata|platita|dinero|sueldo|deposito\w*|pago\w*|"
    r"compra\w*|cargo\w*|cobro\w*|lucas|soles|dolares|ahorros)\b|\[(cci|cuenta|tarjeta)_\d+\]"
)
SALDO_DEBIL = re.compile(r"^(y )?(la |mi |mis )?(plata|platita|dinero|ahorros|lucas)$")

# ---------------------------------------------------------------- cláusulas

SALUDO_INICIAL = re.compile(
    r"^(hola\w*|holi\w*|ola|buenas?( (tardes|noches|dias))?|buenos dias|hey|alo|oe|bro|habla|"
    r"estimad[oa]s?|senor\w*|disculpe|disculpa|amig[oa]|que tal)\b\s*"
)
SOLO_CORTESIA = re.compile(
    r"^((hola|holi|holis|hey|alo|buenas?|buenos dias|buenas (tardes|noches)|buen dia|que tal|"
    r"como (estas|esta|vas)( usted)?|gracias|muchas gracias|mil gracias|graci\w*|chau|chao|chaufa|"
    r"adios|hasta luego|hasta pronto|nos vemos|ok|okey|listo|perfecto|genial|excelente|"
    r"entendido|me salvaste|eso (es|era) todo|ya no necesito nada mas|saludos|oe|bro|amig[oa]|"
    r"joven|hay alguien|una (consulta|pregunta)|tengo una (consulta|pregunta)|wenas|bye|"
    r"se agradece|muy amable|pronto|buen dia\w*|"
    r"(que tenga\w* )?(un )?(excelente|buen) fin de semana|"
    r"que tenga\w* (un )?buen\w* (dia|tarde|noche))\s*)+$"
)
AGRADECIMIENTO = re.compile(r"^(muy amable )?(muchas |mil )?gracias\b|^se agradece\b|^muy amable\b")
PEDIDO = re.compile(
    r"\b(quiero|quisiera|queria|necesito|deseo|requiero|solicito|prefiero|"
    r"me (puede|podria|puedes|podrias|dices|dice|indica|muestra)|puedes|podrias|dime|dame|"
    r"digame|muestra\w*|mostrar|ensena\w*|revisa\w*|chequea\w*|fijate|verifica\w*|ayudame|"
    r"haz|hazme|ver|saber|consult\w*|indica\w*|detall\w*|por favor|porfa|pls|plis|a ver|"
    r"averigua|bloqueen\w*|bloquea|bloqueala|congelen|cierrenla|cierralo|cierrala)\b|"
    r"^(bloque\w*|transfiere\w*|manda\w*|envia\w*|pasa\w*|paga\w*|deposita\w*|"
    r"yapea\w*|abona\w*|devuelve\w*|cancela\w*|dale|ponle|salda|corta\w*|apaga\w*|cierra\w*|"
    r"congela\w*|suspende\w*|anula\w*)\b"
)
SUBORDINADA = re.compile(r"^(antes de|despues de|cuando|si|para|porque|ya que|aunque)\b")
NEGADA = re.compile(
    r"^(no|todavia no|aun no|tampoco|ni)\b(?! (reconozco|hice|he hecho|realice|encuentro|esta|"
    r"aparece|se donde|me llego|funciona|me acuerdo|se si|estoy segur\w*))|"
    r"^(olvidate|olvida|olvidalo|olvidese)\b|\bno (quiero|voy a|deseo|necesito|me muestres|"
    r"muestres|la bloquees|lo bloquees|bloquees|transfieras|mandes)\b(?! que (funcione|"
    r"la usen|se use|nadie|pase))"
)
SEPARADOR = re.compile(r"((?:[!;\n?¿]|\.(?!\d)|,(?!\d))+)")  # "1,800" y "45.90" no parten
CONECTOR = re.compile(r"\b(?:y luego|y despues|y tambien|luego|despues(?! de)|pero|y)\b")


@dataclass(frozen=True)
class Clausula:
    texto: str  # normalizado
    prioridad: int  # 0 = pide algo · 1 = contexto · 2 = subordinada
    posicion: int
    explicita: bool = False  # "quiero…", imperativo o destino de cuenta (no solo una frase corta)


def _prioridad(texto: str, es_pregunta: bool) -> int:
    """Un destino de cuenta o una frase muy corta ("saldo", "mis compras") también son pedidos."""
    if re.search(DESTINO, texto):
        return 0
    if SUBORDINADA.search(texto):
        return 2
    corta = len(texto.split()) <= 3
    return 0 if es_pregunta or corta or PEDIDO.search(texto) else 1


def _clausulas(texto: str) -> list[Clausula]:
    """Parte el mensaje en frases, quita las negadas y las ordena: primero lo que se pide."""
    partes = SEPARADOR.split(texto)
    resultado: list[Clausula] = []
    for i in range(0, len(partes), 2):
        delimitadores = (partes[i - 1] if i else "") + (
            partes[i + 1] if i + 1 < len(partes) else ""
        )
        es_pregunta = "?" in delimitadores or "¿" in delimitadores
        for trozo in CONECTOR.split(normalizar(partes[i])):
            trozo = trozo.strip()
            if trozo and not NEGADA.search(trozo):
                explicita = bool(PEDIDO.search(trozo) or re.search(DESTINO, trozo))
                prioridad = _prioridad(trozo, es_pregunta)
                resultado.append(Clausula(trozo, prioridad, len(resultado), explicita))
    return sorted(resultado, key=lambda c: (c.prioridad, c.posicion))


def _es_saludo(normalizado: str) -> bool:
    if not normalizado or SOLO_CORTESIA.fullmatch(normalizado):
        return True
    return bool(AGRADECIMIENTO.search(normalizado)) and not PEDIDO.search(normalizado)


def _sin_saludo_inicial(texto: str) -> str:
    """'Hola, buenas tardes, quiero…' → 'quiero…' (sobre el texto original, conserva signos)."""
    actual = sin_tildes(texto.lower()).lstrip(" ,.!¡¿")
    while (m := SALUDO_INICIAL.match(actual)) and m.end() > 0:
        actual = actual[m.end() :].lstrip(" ,.!¡")
    return actual


# ---------------------------------------------------------------- resolución


def _criticas(texto: str) -> set[str]:
    return {i for i in INTENCIONES_CRITICAS if _coincide(REGLAS[i], texto)}


def _desempatar(texto: str, criticas: set[str], con_destino: bool) -> Clasificacion:
    """Varias críticas en la MISMA frase: 'ver cargos raros' es mirar, 'cargos raros' sin más es
    bloquear; 'cuánto me queda tras las compras' es saldo; 'mis transferencias' es historial."""
    ver = bool(VER.search(texto))
    pares = {
        frozenset({"bloquear_tarjeta", "consultar_movimientos"}): (
            "consultar_movimientos" if ver else "bloquear_tarjeta"
        ),
        frozenset({"consultar_saldo", "consultar_movimientos"}): (
            "consultar_movimientos" if ver else "consultar_saldo"
        ),
        frozenset({"consultar_saldo", "transferir"}): (
            "transferir" if con_destino else "consultar_saldo"
        ),
        frozenset({"consultar_movimientos", "transferir"}): (
            "transferir" if con_destino else "consultar_movimientos"
        ),
    }
    if intencion := pares.get(frozenset(criticas)):
        return Clasificacion(intencion, CONFIANZA_REGLA_RESUELTA)
    return Clasificacion(sorted(criticas)[0], CONFIANZA_AMBIGUA)


def _critica(texto: str, criticas: set[str]) -> Clasificacion:
    con_destino = bool(re.search(DESTINO, texto))
    if len(criticas) == 1:
        return Clasificacion(criticas.pop(), CONFIANZA_REGLA)
    return _desempatar(texto, criticas, con_destino)


def _no_critica(texto: str) -> Clasificacion | None:
    for intencion in ("consulta_producto", "fuera_de_dominio"):
        if _coincide(REGLAS[intencion], texto):
            return Clasificacion(intencion, CONFIANZA_REGLA)
    if SALDO_DEBIL.match(texto):
        return Clasificacion("consultar_saldo", CONFIANZA_REGLA_RESUELTA)
    return None


def _es_informativa(texto: str, criticas: set[str]) -> bool:
    """'¿Cómo bloqueo una tarjeta si la pierdo?' es informativa; '¿cómo bloqueo MI tarjeta
    ahorita?' es un pedido urgente."""
    if not _coincide(PREGUNTA_INFORMATIVA, texto) or re.search(ROBO, texto):
        return False  # "me robaron la tarjeta, ¿qué hago?" es un pedido
    return not ("bloquear_tarjeta" in criticas and URGENTE_O_PROPIA.search(texto))


def _tema_ajeno(texto: str, criticas: set[str]) -> bool:
    """'Transferir fotos', 'bloquear a alguien en WhatsApp', 'el clima'… salvo un robo o estafa."""
    if _coincide(NO_ES_DINERO, texto):
        return not re.search(ROBO, texto)
    return not criticas and _coincide(REGLAS["fuera_de_dominio"], texto)


def _cuando_fue(texto: str, criticas: set[str]) -> bool:
    """'¿A qué hora me depositó Korven?' pregunta por algo que YA pasó en su cuenta: se ve en los
    movimientos, no en los documentos del banco (pruebas en el celular, 25/10/2026)."""
    if "bloquear_tarjeta" in criticas or not CUANDO_FUE.search(texto):
        return False
    return _coincide(RECIBIDO_O_HISTORIAL, texto)


def _antes_de_las_criticas(texto: str, criticas: set[str]) -> Clasificacion | None:
    """Lo que manda sobre las palabras de una operación: temas ajenos, preguntas, historial."""
    if _tema_ajeno(texto, criticas):
        return Clasificacion("fuera_de_dominio", CONFIANZA_REGLA)
    if _cuando_fue(texto, criticas):
        return Clasificacion("consultar_movimientos", CONFIANZA_REGLA)
    if _es_informativa(texto, criticas):
        return Clasificacion("consulta_producto", CONFIANZA_REGLA)
    if _coincide(RECIBIDO_O_HISTORIAL, texto) and "bloquear_tarjeta" not in criticas:
        return Clasificacion("consultar_movimientos", CONFIANZA_REGLA)
    producto = _coincide(REGLAS["consulta_producto"], texto) and not PRODUCTO_PROPIO.search(texto)
    if producto and criticas <= PREFERIR_PRODUCTO_SOBRE:
        return Clasificacion("consulta_producto", CONFIANZA_REGLA_RESUELTA)
    return None


def _resolver_clausula(texto: str) -> Clasificacion | None:
    criticas = _criticas(texto)
    if re.search(DESTINO, texto) and "transferir" in criticas:
        return _critica(texto, criticas)  # con un destino de cuenta, quiere operar
    previa = _antes_de_las_criticas(texto, criticas)
    if previa is not None:
        return previa
    return _critica(texto, criticas) if criticas else _no_critica(texto)


def _elegir(decididas: list[tuple[Clausula, Clasificacion]]) -> tuple[Clausula, Clasificacion]:
    """Entre los pedidos del primer nivel, una operación pedida de forma explícita gana a una
    pregunta ("sé que cobran comisión, pero igual manda 300 a [CCI_1]"); si no, la primera."""
    primeras = [d for d in decididas if d[0].prioridad == decididas[0][0].prioridad]
    if primeras[0][1].es_critica:
        return primeras[0]  # dos operaciones: la primera ("¿cuánto tengo? y dime mis movimientos")
    explicitas = [d for d in primeras if d[1].es_critica and d[0].explicita]
    return (explicitas or primeras)[0]


def _con_prudencia(
    clausula: Clausula, elegida: Clasificacion, decididas: list[tuple[Clausula, Clasificacion]]
) -> Clasificacion:
    """Si otra frase del mensaje apunta a OTRA operación y la elegida no se pidió de forma
    explícita (quiero…, imperativo, destino), se deriva: un error con confianza alta es peor que
    pasar al asesor (versión 3, 24/10/2026). Derivar todo lo que sale del relato también bajaba
    los errores, pero mandaba al asesor 1 de cada 4 consultas: se descartó."""
    ajenas = {r.intencion for _, r in decididas if r.es_critica} - {elegida.intencion}
    if ajenas and not clausula.explicita:
        return Clasificacion(elegida.intencion, CONFIANZA_PRUDENTE)
    if ajenas:  # dos pedidos explícitos: se atiende el primero
        return Clasificacion(elegida.intencion, min(elegida.confianza, CONFIANZA_REGLA_RESUELTA))
    return elegida


def _decidir(clausulas: list[Clausula]) -> Clasificacion | None:
    decididas = [(c, r) for c in clausulas if (r := _resolver_clausula(c.texto)) is not None]
    if not decididas:
        return None
    clausula, elegida = _elegir(decididas)
    return _con_prudencia(clausula, elegida, decididas) if elegida.es_critica else elegida


def _mensaje_entero(cuerpo: str) -> Clasificacion | None:
    """Si ninguna frase decide sola, el mensaje entero ("…en otra cuenta. Es la [CCI_1], monto
    1,800 soles."). Sin un destino de cuenta, una crítica así es dudosa: se deriva."""
    texto = normalizar(cuerpo)
    decision = _resolver_clausula(texto)
    if decision is not None and decision.es_critica and not re.search(DESTINO, texto):
        return Clasificacion(decision.intencion, CONFIANZA_PRUDENTE)
    return decision


def por_reglas(texto: str) -> Clasificacion | None:
    entidades = extraer_entidades(texto)
    cuerpo = _sin_saludo_inicial(texto)
    normalizado = normalizar(cuerpo)
    if _es_saludo(normalizar(texto)) or not normalizado or CAPACIDADES.search(normalizado):
        return Clasificacion("saludo", CONFIANZA_REGLA, entidades)
    decision = _decidir(_clausulas(cuerpo)) or _mensaje_entero(cuerpo)
    if decision is None:
        return None
    return Clasificacion(decision.intencion, decision.confianza, entidades)


ASESOR = re.compile(r"\b(asesor\w*|humano|persona real|operador\w*|ejecutiv[oa])\b")
SOBRE_EL_ASESOR = re.compile(r"\bque (es|hace|son|hacen)\b|\bcuanto\b|\beres\b")


def pide_asesor(texto: str) -> bool:
    """'asesor', 'quiero hablar con un humano': el cliente pide una persona (la respuesta sin
    información se lo ofrece). Una pregunta sobre asesores ("¿qué hace un asesor?") no."""
    normalizado = normalizar(texto)
    if len(normalizado.split()) > 8 or SOBRE_EL_ASESOR.search(normalizado):
        return False
    if MARCADOR.search(texto) or "monto" in extraer_entidades(texto):
        return False  # "transfiere 100 a mi asesor": es una operación
    return bool(ASESOR.search(normalizado))


def senales_criticas(texto: str) -> bool:
    """Las reglas no decidieron, pero el mensaje habla del dinero o la tarjeta PROPIOS ("algo raro
    pasó con mi tarjeta", "no me cuadra lo de mi cuenta"): el modelo no puede rebajarlo a saludo o
    informativa con confianza alta."""
    return bool(SENAL_PROPIA.search(normalizar(texto)))


# ---------------------------------------------------------------- respaldo con el LLM


def _desde_llm(salida: dict[str, Any], entidades: dict[str, Any], critico: bool) -> Clasificacion:
    """Nunca se confía a ciegas en el JSON del modelo: intención desconocida o confianza inválida
    → confianza 0 (se deriva).

    Además, el modelo NO decide intenciones críticas (decisión del 23/10/2026): medido sin reglas,
    llama3.1:8b acertó 96,7 % y se equivocó con confianza 0,9-1,0, así que su confianza no sirve
    de filtro. Si dice saldo, movimientos, transferencia o bloqueo y las reglas no lo vieron, se
    deriva al asesor. Y si las reglas SÍ vieron señales críticas, tampoco puede rebajar el mensaje
    a saludo o informativa (24/10/2026): se deriva."""
    intencion = salida.get("intencion")
    try:
        confianza = float(salida.get("confianza", 0))
    except (TypeError, ValueError):
        confianza = 0.0
    if intencion not in INTENCIONES or not 0 <= confianza <= 1:
        return Clasificacion("fuera_de_dominio", 0.0, entidades, "llm")
    if intencion in INTENCIONES_CRITICAS or critico:
        confianza = min(confianza, CONFIANZA_CRITICA_LLM)
    return Clasificacion(intencion, confianza, entidades, "llm")


async def clasificar(texto_enmascarado: str, llm: ModeloLenguaje) -> Clasificacion:
    if (resultado := por_reglas(texto_enmascarado)) is not None:
        return resultado
    salida = await llm.clasificar(texto_enmascarado)
    entidades = extraer_entidades(texto_enmascarado)
    return _desde_llm(salida, entidades, senales_criticas(texto_enmascarado))
