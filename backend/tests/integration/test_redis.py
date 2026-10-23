async def test_redis_de_pruebas_responde(redis_pruebas):
    assert await redis_pruebas.ping()
    await redis_pruebas.set("clave", "valor", ex=5)
    assert await redis_pruebas.get("clave") == "valor"
