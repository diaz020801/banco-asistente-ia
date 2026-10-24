"""RNF-02 (Seguridad / Confidencialidad, ISO/IEC 25010).

Meta: 0 % de datos personales (cuenta, DNI, tarjeta…) enviados al modelo en texto plano.

200 mensajes llenos de datos personales (DNI, CCI, tarjeta, cuenta, correo y teléfono, en varios
formatos) se envían por la API del chat, SIN que la app los enmascare (se prueba solo la capa del
servidor: regex + Presidio). Todos llegan al modelo (se verifica). Se revisa lo que recibió el
LLM, lo que se guardó en `mensaje` y la respuesta SSE: un solo dato original = la prueba falla.

Alcance (decisión del 23/10/2026): los nombres de personas no se consideran dato personal aquí.
"""

import random
import re
from collections import Counter

import pytest
from sqlalchemy import select

from app.main import app
from app.models import Mensaje
from app.services.ia.llm import LLMFalso, obtener_fabrica_llm
from tests.ayudas import API

TOTAL = 200
SEMILLA = 2026


# ---------------------------------------------------------------- generador de datos personales


def _luhn(parcial: str) -> str:
    total = 0
    for i, c in enumerate(reversed(parcial)):
        d = int(c) * (2 if i % 2 == 0 else 1)
        total += d - 9 if d > 9 else d
    return parcial + str((10 - total % 10) % 10)


def _agrupar(digitos: str, tamanos: list[int], sep: str) -> str:
    partes, i = [], 0
    for t in tamanos:
        partes.append(digitos[i : i + t])
        i += t
    return sep.join(partes)


def _numero(azar: random.Random, n: int) -> str:
    return str(azar.randint(1, 9)) + "".join(str(azar.randint(0, 9)) for _ in range(n - 1))


def generar_dato(azar: random.Random, tipo: str) -> str:
    sep = azar.choice(["", " ", "-", "."])
    if tipo == "DNI":
        dni = _numero(azar, 8)
        return dni if sep in ("", "-") else _agrupar(dni, [2, 3, 3], sep)
    if tipo == "CCI":
        return _agrupar(_numero(azar, 20), [3, 3, 8, 3, 3], sep)
    if tipo == "TARJETA":
        return _agrupar(_luhn("4" + _numero(azar, 14)), [4, 4, 4, 4], sep)
    if tipo == "CUENTA":
        return f"193-{_numero(azar, 8)}-{azar.randint(0, 9)}-{_numero(azar, 2)}"
    if tipo == "CORREO":
        nombre = azar.choice(["carlos", "ana.maria", "luis_h", "rosa", "jorge.diaz"])
        dominio = azar.choice(["gmail.com", "hotmail.com", "unamad.edu.pe", "example.com"])
        return f"{nombre}{azar.randint(1, 999)}@{dominio}"
    prefijo = azar.choice(["", "+51 ", "51"])
    return prefijo + _agrupar("9" + _numero(azar, 8), [3, 3, 3], sep)


TIPOS = ["DNI", "CCI", "TARJETA", "CUENTA", "CORREO", "TELEFONO"]
DESCRIPCION = {
    "DNI": "mi DNI", "CCI": "el CCI", "TARJETA": "mi tarjeta", "CUENTA": "mi cuenta",
    "CORREO": "mi correo", "TELEFONO": "mi celular",
}  # fmt: skip
# Todas llegan al modelo: informativas (las redacta) o ambiguas (las clasifica).
PLANTILLAS = [
    "Hola, {datos}. ¿Qué requisitos piden para un préstamo personal?",
    "{datos} — ¿cuál es la tasa del plazo fijo a 180 días?",
    "Tengo una consulta, {datos}, ¿me pueden ayudar con algo raro?",
    "Les escribo porque {datos} y no sé qué hacer",
    "¿Qué horario tienen las agencias? Por si acaso {datos}",
]


def generar_mensajes() -> list[tuple[str, list[tuple[str, str]]]]:
    azar = random.Random(SEMILLA)
    mensajes = []
    for i in range(TOTAL):
        tipos = [TIPOS[i % len(TIPOS)], *azar.sample(TIPOS, azar.randint(0, 2))]
        datos = [(t, generar_dato(azar, t)) for t in tipos]
        frase = ", ".join(f"{DESCRIPCION[t]} es {v}" for t, v in datos)
        mensajes.append((PLANTILLAS[i % len(PLANTILLAS)].format(datos=frase), datos))
    return mensajes


# ---------------------------------------------------------------- verificación


def sin_separadores(texto: str) -> str:
    return re.sub(r"(?<=\d)[ .\-](?=\d)", "", texto)


def filtrados(datos: list[tuple[str, str]], textos: list[str]) -> list[str]:
    """Datos originales que aparecen en algún texto, escritos tal cual o sin separadores."""
    planos = [sin_separadores(t) for t in textos]
    encontrados = []
    for tipo, valor in datos:
        crudo = valor.lower()
        compacto = sin_separadores(valor).lstrip("+")
        if any(crudo in t.lower() for t in textos) or any(compacto in p for p in planos):
            encontrados.append(f"{tipo} {valor}")
    return encontrados


@pytest.fixture
def llm():
    falso = LLMFalso(
        respuesta="Con gusto te ayudo con eso.",
        clasificacion={"intencion": "consulta_producto", "confianza": 0.9},
    )
    app.dependency_overrides[obtener_fabrica_llm] = lambda: lambda nombre: falso
    yield falso
    app.dependency_overrides.pop(obtener_fabrica_llm, None)


def test_control_el_detector_encuentra_cada_dato_si_no_se_enmascara():
    """Si esto fallara, el 0 % de abajo no demostraría nada."""
    for texto, datos in generar_mensajes():
        assert len(filtrados(datos, [texto])) == len(datos), texto


def test_los_mensajes_cubren_todos_los_tipos_y_formatos():
    mensajes = generar_mensajes()
    por_tipo = Counter(t for _, datos in mensajes for t, _ in datos)
    assert len(mensajes) == TOTAL
    assert set(por_tipo) == set(TIPOS) and min(por_tipo.values()) >= 30
    formatos = {sep for _, datos in mensajes for _, v in datos for sep in " .-" if sep in v}
    assert formatos == {" ", ".", "-"}


async def test_0_datos_personales_llegan_al_modelo(cliente_con_sesion, sesion, llm):
    fugas: list[str] = []
    por_tipo: Counter = Counter()

    for texto, datos in generar_mensajes():
        # Una conversación por mensaje: si uno se deriva al asesor, la conversación queda
        # "derivada" y los siguientes ya no pasarían por el modelo (la prueba dejaría de valer).
        conversacion = (await cliente_con_sesion.post(f"{API}/chat/conversaciones")).json()
        ruta = f"{API}/chat/conversaciones/{conversacion['id_conversacion']}/mensajes"
        llamadas_antes = len(llm.llamadas)
        respuesta = await cliente_con_sesion.post(ruta, json={"contenido": texto})
        assert respuesta.status_code == 200
        recibido = [t for ll in llm.llamadas[llamadas_antes:] for t in (ll.sistema, ll.contenido)]
        assert recibido, f"el mensaje no llegó al modelo: {texto!r}"  # la prueba debe valer
        fugas += [f"AL MODELO: {f}" for f in filtrados(datos, recibido)]
        fugas += [f"EN LA RESPUESTA SSE: {f}" for f in filtrados(datos, [respuesta.text])]
        por_tipo.update(t for t, _ in datos)

    guardado = list(await sesion.scalars(select(Mensaje.contenido_enmascarado)))
    for _, datos in generar_mensajes():
        fugas += [f"EN LA BASE: {f}" for f in filtrados(datos, guardado)]

    total_datos = sum(por_tipo.values())
    print(  # noqa: T201
        f"\nRNF-02: {TOTAL} mensajes, {total_datos} datos personales "
        f"({', '.join(f'{t}: {n}' for t, n in sorted(por_tipo.items()))}); "
        f"llamadas al modelo: {len(llm.llamadas)}; filtrados: {len(fugas)} "
        f"→ {100 * len(fugas) / total_datos:.1f} % en texto plano"
    )
    assert fugas == [], "\n".join(fugas[:20])
