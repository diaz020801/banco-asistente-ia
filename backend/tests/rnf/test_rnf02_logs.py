"""RNF-02: los logs nunca contienen datos personales (CLAUDE.md: ni en logs).

Se hacen peticiones con datos personales en la query (?cci=), en el cuerpo del chat (DNI,
tarjeta, correo, celular) y en un login fallido (documento y tarjeta), se captura la salida REAL
de los logs y se verifica que no aparece ninguno.
"""

import json

from app.logs import _sin_datos_personales
from scripts.semilla import CLIENTES, numero_tarjeta
from tests.ayudas import API, login

DATOS = {
    "cci": "00219311223344012012",
    "dni": "45678912",
    "tarjeta": "4557 8912 3456 7890",
    "correo": "ana.rojas@example.com",
    "celular": "987654321",
}


def lineas_de_log(salida: str) -> list[dict]:
    return [json.loads(x) for x in salida.splitlines() if x.startswith("{")]


async def test_ningun_dato_personal_llega_a_los_logs(cliente_con_sesion, capfd):
    capfd.readouterr()  # descartar lo anterior
    await cliente_con_sesion.get(f"{API}/transferencias/titular", params={"cci": DATOS["cci"]})
    conversacion = (await cliente_con_sesion.post(f"{API}/chat/conversaciones")).json()
    await cliente_con_sesion.post(
        f"{API}/chat/conversaciones/{conversacion['id_conversacion']}/mensajes",
        json={
            "contenido": (
                f"mi dni es {DATOS['dni']}, tarjeta {DATOS['tarjeta']}, correo {DATOS['correo']} "
                f"y celular {DATOS['celular']}: ¿qué tasa paga el plazo fijo?"
            )
        },
    )
    cliente_con_sesion.headers.pop("Authorization")
    await login(cliente_con_sesion, "654321")  # clave mala → acceso_fallido

    salida = capfd.readouterr().out
    eventos = lineas_de_log(salida)
    nombres = {e["event"] for e in eventos}
    assert {"peticion", "chat_respuesta", "acceso_fallido"} <= nombres  # la prueba vale

    sensibles = [
        *DATOS.values(),
        CLIENTES[0].documento,
        numero_tarjeta(CLIENTES[0].prefijo_tarjeta),
    ]
    for dato in sensibles:
        assert dato not in salida, f"dato personal en los logs: {dato}"
        assert dato.replace(" ", "") not in salida.replace(" ", "")


async def test_una_linea_por_peticion_sin_query_y_con_trace_id(cliente_con_sesion, capfd):
    capfd.readouterr()
    respuesta = await cliente_con_sesion.get(
        f"{API}/transferencias/titular", params={"cci": DATOS["cci"]}
    )
    peticion = next(e for e in lineas_de_log(capfd.readouterr().out) if e["event"] == "peticion")
    assert peticion["ruta"] == f"{API}/transferencias/titular"  # sin "?cci=…"
    assert peticion["estado"] == respuesta.status_code
    assert peticion["trace_id"] == respuesta.headers["x-trace-id"]
    assert peticion["duracion_ms"] >= 0 and peticion["level"] == "info"


def test_filtro_enmascara_textos_y_omite_campos_sensibles():
    evento = {
        "event": "algo",
        "detalle": f"el cliente con dni {DATOS['dni']} escribió a {DATOS['correo']}",
        "contenido": "cualquier cosa",
        "clave": "123456",
        "monto": 100,
    }
    limpio = _sin_datos_personales(None, "info", evento)
    assert DATOS["dni"] not in limpio["detalle"] and DATOS["correo"] not in limpio["detalle"]
    assert "[DNI_1]" in limpio["detalle"]
    assert limpio["contenido"] == limpio["clave"] == "[omitido]"
    assert limpio["monto"] == 100


def test_campos_del_servidor_no_se_enmascaran_pero_el_resto_si():
    # Regresión: un trace_id hex con 8 dígitos seguidos se enmascaraba como DNI.
    evento = {"trace_id": "ca3196c416454305b85bff46984ce647", "detalle": f"dni {DATOS['dni']}"}
    limpio = _sin_datos_personales(None, "info", evento)
    assert limpio["trace_id"] == evento["trace_id"]
    assert DATOS["dni"] not in limpio["detalle"]
