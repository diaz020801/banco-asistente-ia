from sqlalchemy import text

from app.database import get_db, motor


async def test_get_db_entrega_una_sesion_que_conecta(motor_pruebas):
    async for sesion in get_db():
        assert await sesion.scalar(text("SELECT 1")) == 1
    await motor.dispose()
