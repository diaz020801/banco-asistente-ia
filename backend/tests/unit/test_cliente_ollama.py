"""ClienteOllama contra un Ollama SIMULADO (httpx.MockTransport). Nunca se llama al modelo real."""

import json

import httpx

from app.services.ia.llm import ESQUEMA_CLASIFICACION, RESPUESTA_SIN_MODELO, ClienteOllama


def cliente(manejador) -> tuple[ClienteOllama, list[dict]]:
    recibidos: list[dict] = []

    def registrar(peticion: httpx.Request) -> httpx.Response:
        recibidos.append(json.loads(peticion.content))
        return manejador(peticion)

    llm = ClienteOllama("http://ollama", "llama3.1:8b", transporte=httpx.MockTransport(registrar))
    return llm, recibidos


def ndjson(*partes: str) -> bytes:
    lineas = [json.dumps({"message": {"content": p}, "done": False}) for p in partes]
    lineas.append(json.dumps({"message": {"content": ""}, "done": True}))
    return "\n".join(lineas).encode()


async def test_generar_en_streaming_con_respuesta_corta_y_modelo_residente():
    llm, recibidos = cliente(lambda _: httpx.Response(200, content=ndjson("La TEA", " es 3%.")))
    fragmentos = [f async for f in llm.generar("sistema", "¿qué tasa paga?")]
    assert fragmentos == ["La TEA", " es 3%."]
    cuerpo = recibidos[0]
    assert cuerpo["stream"] is True and cuerpo["keep_alive"] == "30m"
    assert cuerpo["options"]["num_predict"] == 150
    assert cuerpo["messages"] == [
        {"role": "system", "content": "sistema"},
        {"role": "user", "content": "¿qué tasa paga?"},
    ]
    assert llm.nombre == "ollama:llama3.1:8b"


async def test_generar_si_ollama_no_responde_da_un_aviso():
    def caido(_):
        raise httpx.ConnectError("sin conexión")

    llm, _ = cliente(caido)
    assert [f async for f in llm.generar("s", "m")] == [RESPUESTA_SIN_MODELO]


async def test_clasificar_con_json_con_esquema_y_temperatura_cero():
    salida = {"intencion": "consultar_saldo", "confianza": 0.93}
    respuesta = {"message": {"content": json.dumps(salida)}, "done": True}
    llm, recibidos = cliente(lambda _: httpx.Response(200, json=respuesta))
    assert await llm.clasificar("cuanto tengo") == salida
    cuerpo = recibidos[0]
    assert cuerpo["format"] == ESQUEMA_CLASIFICACION
    assert cuerpo["options"]["temperature"] == 0 and cuerpo["stream"] is False


async def test_clasificar_con_respuesta_invalida_devuelve_vacio():
    casos = [
        httpx.Response(500),
        httpx.Response(200, json={"message": {"content": "esto no es json"}}),
        httpx.Response(200, json={"sin": "message"}),
        httpx.Response(200, json={"message": {"content": "[1, 2]"}}),
    ]
    for caso in casos:
        llm, _ = cliente(lambda _, c=caso: c)
        assert await llm.clasificar("x") == {}
