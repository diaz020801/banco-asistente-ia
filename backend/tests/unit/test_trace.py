from app.middleware.trace import TraceIdMiddleware


async def test_trace_id_no_toca_eventos_que_no_son_http():
    recibidos = []

    async def app(scope, receive, send):
        recibidos.append(scope)

    await TraceIdMiddleware(app)({"type": "lifespan"}, None, None)
    assert recibidos == [{"type": "lifespan"}]
