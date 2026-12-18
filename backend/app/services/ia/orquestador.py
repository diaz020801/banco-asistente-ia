"""Orquestador del chat: el flujo de la sección 4 de CONTENIDO_BACKEND_BANCO.md.

    texto del cliente → enmascarado (servidor) → clasificación → decisión:
      - confianza < 0.80          → derivación a un asesor humano
      - crítica (saldo, movimientos, transferencia, bloqueo)
                                  → plantilla con datos reales; si cambia datos, ACCIÓN PENDIENTE
      - informativa               → caché semántica; si no está, el modelo redacta en streaming
                                    y la respuesta se guarda en la caché (RAG en la capa 6)
    → eventos SSE (meta, token, accion, derivar, done) → se guarda solo texto enmascarado.

La IA nunca ejecuta nada. Los valores reales que la app mandó en `entidades` (y los que el
enmascarado del servidor encontró) solo se usan aquí para armar la acción pendiente.

El generador abre su propia sesión de base y no retiene la conexión mientras el modelo redacta:
con 50 chats simultáneos el pool (15 conexiones) no alcanza si cada uno la retiene (RNF-04).
"""

import json
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import SesionLocal
from app.logs import log
from app.models import Asesor, Conversacion, Derivacion, Mensaje, ModeloIA
from app.schemas.cuentas import CuentaSalida
from app.schemas.tarjetas import TarjetaSalida
from app.services import acciones, cuentas, tarjetas, transferencias
from app.services.errores import NoEncontradoError
from app.services.ia import borrador, cache, plantillas, rag
from app.services.ia.clasificador import (
    CONFIANZA_REGLA,
    Clasificacion,
    clasificar,
    extraer_entidades,
    normalizar,
    pide_asesor,
    por_reglas,
)
from app.services.ia.embeddings import EmbeddingsNoDisponiblesError, ModeloEmbeddings
from app.services.ia.enmascarado import enmascarar
from app.services.ia.llm import RESPUESTA_SIN_MODELO, FabricaLLM, ModeloLenguaje

Evento = dict[str, str]
LIMITE_MOVIMIENTOS = 5
SISTEMA_PRODUCTOS = (
    "Eres el asistente del Banco Amazónico (banco emulado, datos de prueba). Responde en español, "
    "en no más de 3 oraciones, solo sobre productos y servicios del banco. Si no sabes, dilo."
)


def evento(nombre: str, datos: dict[str, Any]) -> Evento:
    return {"event": nombre, "data": json.dumps(datos, ensure_ascii=False, default=str)}


@dataclass(frozen=True)
class EntradaChat:
    id_cliente: uuid.UUID
    id_conversacion: uuid.UUID
    contenido: str
    entidades: dict[str, str]
    trace_id: str
    inicio: float  # time.perf_counter() al recibir la petición


@dataclass(frozen=True)
class Servicios:
    """Dependencias externas del orquestador (las pruebas las reemplazan)."""

    fabrica: FabricaLLM
    embeddings: ModeloEmbeddings
    redis: Redis


@dataclass
class Plan:
    """Qué responder: texto de plantilla o streaming del modelo, más eventos extra."""

    intencion: str | None
    confianza: float | None
    origen: str  # plantilla | cache | llm | asesor
    texto: str = ""
    stream: AsyncIterator[str] | None = None
    extras: list[Evento] = field(default_factory=list)
    cachear: cache.Consulta | None = None  # si viene del modelo y se puede cachear
    fuentes: list[str] = field(default_factory=list)  # documentos del RAG usados


@dataclass(frozen=True)
class Contexto:
    db: AsyncSession
    entrada: EntradaChat
    clasificacion: Clasificacion
    texto: str  # ya enmascarado
    valores: dict[str, str]  # marcador → valor real (nunca sale de aquí)
    llm: ModeloLenguaje
    servicios: Servicios
    modelo: str  # "azul:1.0": clave de la caché
    consulta: cache.Consulta | None = None  # ya calculada si la pregunta es cacheable
    pendiente: borrador.Borrador | None = None  # transferencia a medias del mensaje anterior

    def plan(self, texto: str, extras: list[Evento] | None = None) -> Plan:
        c = self.clasificacion
        return Plan(c.intencion, c.confianza, "plantilla", texto, extras=extras or [])


# ---------------------------------------------------------------- consultas


async def _saldo(ctx: Contexto) -> Plan:
    return ctx.plan(plantillas.saldo(await cuentas.obtener_cuentas(ctx.db, ctx.entrada.id_cliente)))


def _cuenta_por_moneda(lista: list[CuentaSalida], moneda: str | None) -> CuentaSalida | None:
    return next((c for c in lista if c.moneda == (moneda or "PEN")), lista[0] if lista else None)


def _moneda_pedida(ctx: Contexto) -> str | None:
    if ctx.clasificacion.entidades.get("moneda"):
        return ctx.clasificacion.entidades["moneda"]
    return "USD" if "dolar" in normalizar(ctx.texto) else None


async def _movimientos(ctx: Contexto) -> Plan:
    lista = await cuentas.obtener_cuentas(ctx.db, ctx.entrada.id_cliente)
    cuenta = _cuenta_por_moneda(lista, _moneda_pedida(ctx))
    if cuenta is None:
        return ctx.plan(plantillas.saldo([]))
    movimientos = await cuentas.obtener_movimientos(
        ctx.db, ctx.entrada.id_cliente, cuenta.id_cuenta, LIMITE_MOVIMIENTOS
    )
    return ctx.plan(plantillas.movimientos(cuenta, movimientos))


# ---------------------------------------------------------------- bloqueo de tarjeta


def _ultimos4_pedidos(ctx: Contexto) -> str | None:
    if ultimos4 := ctx.clasificacion.entidades.get("ultimos4"):
        return ultimos4
    for marcador in ctx.clasificacion.entidades.get("marcadores", []):
        if marcador.startswith(("[TARJETA_", "[NUMERO_")) and marcador in ctx.valores:
            return ctx.valores[marcador].replace(" ", "").replace("-", "")[-4:]
    return None


async def _tarjetas_elegibles(ctx: Contexto) -> list[TarjetaSalida]:
    """Tarjetas activas del cliente; si mencionó los últimos 4 dígitos, solo esa."""
    pedidos = _ultimos4_pedidos(ctx)
    return [
        t
        for t in await tarjetas.listar_tarjetas(ctx.db, ctx.entrada.id_cliente)
        if t.estado == "activa" and (pedidos is None or t.ultimos4 == pedidos)
    ]


def _tipo_de_bloqueo(texto: str) -> str:
    definitivo = any(p in normalizar(texto) for p in ("definitiv", "permanente"))
    return "bloqueada" if definitivo else "bloqueo_temporal"


async def _bloqueo(ctx: Contexto) -> Plan:
    elegibles = await _tarjetas_elegibles(ctx)
    if not elegibles:
        return ctx.plan(plantillas.sin_tarjeta_activa())
    if len(elegibles) > 1:
        return ctx.plan(plantillas.elegir_tarjeta([t.ultimos4 for t in elegibles]))

    tarjeta = elegibles[0]
    tipo = _tipo_de_bloqueo(ctx.texto)
    accion = await acciones.crear_accion_pendiente(
        ctx.db,
        ctx.entrada.id_conversacion,
        "bloquear_tarjeta",
        {"id_tarjeta": str(tarjeta.id_tarjeta), "tipo": tipo},
    )
    await ctx.db.commit()
    resumen = {"ultimos4": tarjeta.ultimos4, "tipo": tipo}
    datos = {"id_accion": str(accion.id_accion), "tipo": "bloquear_tarjeta", "resumen": resumen}
    return ctx.plan(plantillas.bloqueo_preparado(tarjeta.ultimos4, tipo), [evento("accion", datos)])


# ---------------------------------------------------------------- transferencia


def _destino(ctx: Contexto) -> tuple[str | None, str | None]:
    """(cci, numero_de_cuenta) reales a partir de los marcadores del mensaje."""
    for marcador in ctx.clasificacion.entidades.get("marcadores", []):
        valor = ctx.valores.get(marcador)
        if valor and marcador.startswith("[CCI_"):
            return valor, None
        if valor and marcador.startswith("[CUENTA_"):
            return None, valor
    return None, None


def _faltantes(monto: Decimal | None, cci: str | None, numero: str | None) -> list[str]:
    faltan = [] if monto else ["el monto (por ejemplo, S/ 100)"]
    if not (cci or numero):
        faltan.append("el CCI o el número de cuenta de destino")
    return faltan


def _datos_transferencia(ctx: Contexto) -> borrador.Borrador:
    """Lo que trae este mensaje, completado con lo que quedó del anterior."""
    previo = ctx.pendiente or borrador.Borrador()
    entidades = ctx.clasificacion.entidades
    monto = entidades.get("monto")
    if monto is None and ctx.pendiente is not None:
        monto = borrador.monto_suelto(ctx.texto) or previo.monto
    cci, numero = _destino(ctx)
    if not (cci or numero):
        cci, numero = previo.cci, previo.numero
    return borrador.Borrador(monto, entidades.get("moneda") or previo.moneda, cci, numero)


async def _transferir(ctx: Contexto) -> Plan:
    datos = _datos_transferencia(ctx)
    monto, cci, numero = datos.monto, datos.cci, datos.numero
    moneda = datos.moneda or "PEN"
    redis, id_conversacion = ctx.servicios.redis, ctx.entrada.id_conversacion
    if faltan := _faltantes(monto, cci, numero):
        await borrador.guardar(redis, id_conversacion, datos)
        texto = plantillas.transferencia_faltan_datos(faltan, monto, moneda, bool(cci or numero))
        return ctx.plan(texto)
    await borrador.borrar(redis, id_conversacion)

    lista = await cuentas.obtener_cuentas(ctx.db, ctx.entrada.id_cliente)
    origen = next((c for c in lista if c.moneda == moneda), None)
    try:
        destino = await transferencias.cuenta_por_destino(ctx.db, cci, numero)
    except NoEncontradoError:
        return ctx.plan(plantillas.transferencia_no_posible("no encontré esa cuenta en el banco"))
    if motivo := _motivo_rechazo(origen, destino, monto, moneda):
        return ctx.plan(plantillas.transferencia_no_posible(motivo))
    return await _preparar_transferencia(ctx, origen, destino, monto, moneda, cci, numero)


def _motivo_rechazo(origen, destino, monto: Decimal, moneda: str) -> str | None:
    if origen is None:
        return f"no tienes una cuenta en {plantillas.SIMBOLO[moneda]}"
    if destino.id_cuenta == origen.id_cuenta:
        return "la cuenta de destino es la misma de origen"
    if destino.moneda != moneda:
        return "la cuenta de destino está en otra moneda"
    if origen.saldo < monto:
        return f"tu saldo disponible es {plantillas.dinero(origen.saldo, moneda)}"
    return None


async def _preparar_transferencia(ctx, origen, destino, monto, moneda, cci, numero) -> Plan:
    titular = (await transferencias.titular_por_cci(ctx.db, destino.cci)).titular
    accion = await acciones.crear_accion_pendiente(
        ctx.db,
        ctx.entrada.id_conversacion,
        "transferir",
        {
            "id_cuenta_origen": str(origen.id_cuenta),
            "cci_destino": cci,
            "cuenta_destino": numero,
            "monto": str(monto),
            "moneda": moneda,
        },
    )
    await ctx.db.commit()
    saldo_despues = origen.saldo - monto
    resumen = {
        "monto": str(monto),
        "moneda": moneda,
        "titular_destino": titular,
        "cuenta_origen": origen.nombre,
        "saldo_despues": str(saldo_despues),
    }
    datos = {"id_accion": str(accion.id_accion), "tipo": "transferir", "resumen": resumen}
    texto = plantillas.transferencia_preparada(monto, moneda, titular, origen.nombre, saldo_despues)
    return ctx.plan(texto, [evento("accion", datos)])


# ---------------------------------------------------------------- otras


async def consulta_de_cache(
    embeddings: ModeloEmbeddings, modelo: str, texto: str
) -> cache.Consulta | None:
    """None si la pregunta no se puede cachear o si los embeddings no responden (se sigue sin
    caché: la caché acelera, nunca bloquea)."""
    if not cache.es_cacheable(texto):
        return None
    try:
        vector = await embeddings.embeber(texto)
    except EmbeddingsNoDisponiblesError:
        return None
    return cache.Consulta(modelo, texto, cache.firma_entidades(texto), vector)


async def _vector(embeddings: ModeloEmbeddings, texto: str) -> list[float] | None:
    try:
        return await embeddings.embeber(texto)
    except EmbeddingsNoDisponiblesError:
        return None


async def preparar_informativa(
    db: AsyncSession, llm: ModeloLenguaje, texto: str, vector: list[float] | None
) -> tuple[AsyncIterator[str] | None, list[str]]:
    """RAG: busca los fragmentos oficiales y arma la respuesta del modelo con ellos.

    Devuelve (None, []) si no hay ningún fragmento relevante: el asistente no inventa."""
    fragmentos = await rag.buscar(db, vector) if vector is not None else []
    if not fragmentos:
        return None, []
    mensaje = rag.mensaje_con_contexto(texto, fragmentos)
    return llm.generar(rag.SISTEMA_RAG, mensaje), rag.fuentes(fragmentos)


async def _producto(ctx: Contexto) -> Plan:
    """La caché ya se consultó en `_planificar`: aquí responde el modelo con RAG."""
    c = ctx.clasificacion
    vector = (
        ctx.consulta.vector if ctx.consulta else await _vector(ctx.servicios.embeddings, ctx.texto)
    )
    stream, fuentes = await preparar_informativa(ctx.db, ctx.llm, ctx.texto, vector)
    if stream is None:
        return ctx.plan(plantillas.sin_informacion())
    return Plan(
        c.intencion, c.confianza, "llm", stream=stream, cachear=ctx.consulta, fuentes=fuentes
    )


async def _saludo(ctx: Contexto) -> Plan:
    return ctx.plan(plantillas.saludo())


async def _fuera_de_dominio(ctx: Contexto) -> Plan:
    return ctx.plan(plantillas.fuera_de_dominio())


async def _registrar_derivacion(
    db: AsyncSession, id_conversacion: uuid.UUID, motivo: str
) -> str | None:
    """Deja la conversación en manos de un asesor. Devuelve su nombre."""
    asesor = await db.scalar(select(Asesor).where(Asesor.is_active.is_(True)).limit(1))
    db.add(
        Derivacion(
            id_conversacion=id_conversacion,
            id_asesor=asesor.id_asesor if asesor else None,
            motivo=motivo,
        )
    )
    conversacion = await db.get(Conversacion, id_conversacion)
    conversacion.estado = "derivada"
    await db.commit()
    return asesor.nombres if asesor else None


async def _derivar(ctx: Contexto) -> Plan:
    c = ctx.clasificacion
    motivo = f"confianza {c.confianza:.2f} < 0.80 ({c.intencion}, {c.fuente})"
    nombre = await _registrar_derivacion(ctx.db, ctx.entrada.id_conversacion, motivo)
    return ctx.plan(plantillas.derivacion(nombre), [evento("derivar", {"asesor": nombre})])


async def _asesor_pedido(db: AsyncSession, id_conversacion: uuid.UUID) -> Plan:
    """El cliente escribió "asesor" (se lo ofrece la respuesta sin información): sin modelo."""
    motivo = "el cliente pidió hablar con un asesor"
    nombre = await _registrar_derivacion(db, id_conversacion, motivo)
    extras = [evento("derivar", {"asesor": nombre})]
    return Plan(None, None, "plantilla", plantillas.asesor_pedido(nombre), extras=extras)


MANEJADORES: dict[str, Callable[[Contexto], Awaitable[Plan]]] = {
    "consultar_saldo": _saldo,
    "consultar_movimientos": _movimientos,
    "bloquear_tarjeta": _bloqueo,
    "transferir": _transferir,
    "consulta_producto": _producto,
    "saludo": _saludo,
    "fuera_de_dominio": _fuera_de_dominio,
}


async def decidir(ctx: Contexto) -> Plan:
    if not ctx.clasificacion.es_confiable:
        return await _derivar(ctx)
    return await MANEJADORES[ctx.clasificacion.intencion](ctx)


# ---------------------------------------------------------------- flujo y SSE


async def clave_de_cache(db: AsyncSession, modelo: ModeloIA) -> str:
    """Modelo + versión de los documentos: un cambio Blue-Green o una recarga del RAG invalida
    la caché."""
    return f"{modelo.color}:{modelo.version}:{await rag.version_documentos(db)}"


async def _planificar(
    db: AsyncSession, entrada: EntradaChat, servicios: Servicios, modelo: ModeloIA,
    texto: str, valores: dict,
) -> Plan:  # fmt: skip
    """Orden pensado para RNF-01: reglas (instantáneas) → si no es crítica, caché → recién ahí el
    modelo (clasificar ~600 ms). Lo crítico nunca pasa por la caché."""
    conversacion = await db.get(Conversacion, entrada.id_conversacion)
    if conversacion.estado == "derivada":
        return Plan(None, None, "asesor", plantillas.conversacion_derivada())
    if pide_asesor(texto):
        return await _asesor_pedido(db, entrada.id_conversacion)
    reglas = por_reglas(texto)
    pendiente = await _transferencia_pendiente(
        servicios.redis, entrada.id_conversacion, reglas, texto
    )
    if pendiente is not None:
        reglas = Clasificacion("transferir", CONFIANZA_REGLA, extraer_entidades(texto))
    clave = await clave_de_cache(db, modelo)
    consulta = None
    if reglas is None or reglas.intencion == "consulta_producto":
        consulta = await consulta_de_cache(servicios.embeddings, clave, texto)
        if consulta and (acierto := await cache.buscar(servicios.redis, consulta)):
            return Plan(
                "consulta_producto", CONFIANZA_REGLA, "cache", acierto.respuesta,
                fuentes=acierto.fuentes,
            )  # fmt: skip
    llm = servicios.fabrica(modelo.nombre)
    clasificacion = reglas or await clasificar(texto, llm)
    contexto = Contexto(
        db, entrada, clasificacion, texto, valores, llm, servicios, clave, consulta, pendiente
    )
    return await decidir(contexto)


async def _transferencia_pendiente(
    redis: Redis, id_conversacion: uuid.UUID, reglas: Clasificacion | None, texto: str
) -> borrador.Borrador | None:
    """Si el mensaje anterior dejó una transferencia a medias y este trae el monto o la cuenta, la
    continúa. Si el cliente pidió otra cosa, se descarta: solo vale para el mensaje siguiente."""
    previo = await borrador.leer(redis, id_conversacion)
    if previo is None:
        return None
    if borrador.completa(reglas, texto):
        return previo
    await borrador.borrar(redis, id_conversacion)
    return None


async def modelo_de_la_conversacion(db: AsyncSession, id_conversacion: uuid.UUID) -> ModeloIA:
    """El modelo con el que EMPEZÓ la conversación: termina con él aunque se active otro
    (drenado, RNF-04)."""
    conversacion = await db.get(Conversacion, id_conversacion)
    return await db.get(ModeloIA, conversacion.id_modelo)


async def _fragmentos(plan: Plan) -> AsyncIterator[str]:
    if plan.stream is not None:
        async for fragmento in plan.stream:
            yield fragmento
    else:
        for fragmento in plantillas.trocear(plan.texto):
            yield fragmento


def _ms(desde: float) -> int:
    return round((time.perf_counter() - desde) * 1000)


async def _guardar(
    db: AsyncSession, entrada: EntradaChat, texto_cliente: str, plan: Plan, respuesta: str,
    ttft_ms: int, total_ms: int,
) -> None:  # fmt: skip
    """Solo texto enmascarado. La respuesta también pasa por el enmascarado, por si acaso."""
    comunes = {"id_conversacion": entrada.id_conversacion, "trace_id": entrada.trace_id}
    db.add(Mensaje(rol="cliente", contenido_enmascarado=texto_cliente, **comunes))
    db.add(
        Mensaje(
            rol="asistente",
            contenido_enmascarado=enmascarar(respuesta).texto,
            intencion=plan.intencion,
            confianza=Decimal(str(plan.confianza)) if plan.confianza is not None else None,
            origen=plan.origen,
            ttft_ms=ttft_ms,
            latencia_total_ms=total_ms,
            **comunes,
        )
    )
    await db.commit()


async def _guardar_en_cache(servicios: Servicios, plan: Plan, respuesta: str) -> None:
    if plan.cachear and respuesta.strip() and respuesta != RESPUESTA_SIN_MODELO:
        await cache.guardar(servicios.redis, plan.cachear, respuesta, plan.fuentes)


async def _atender(
    db: AsyncSession, entrada: EntradaChat, servicios: Servicios
) -> AsyncIterator[Evento]:
    modelo = await modelo_de_la_conversacion(db, entrada.id_conversacion)
    enmascarado = enmascarar(entrada.contenido)
    valores = enmascarado.originales | entrada.entidades
    plan = await _planificar(db, entrada, servicios, modelo, enmascarado.texto, valores)
    # Se devuelve la conexión al pool mientras el modelo redacta (segundos con Ollama);
    # _guardar toma otra al final.
    await db.commit()
    yield evento(
        "meta",
        {
            "intencion": plan.intencion,
            "confianza": plan.confianza,
            "trace_id": entrada.trace_id,
            "modelo": {"color": modelo.color, "version": modelo.version},
        },
    )

    partes: list[str] = []
    ttft_ms = 0
    async for fragmento in _fragmentos(plan):
        ttft_ms = ttft_ms or _ms(entrada.inicio)
        partes.append(fragmento)
        yield evento("token", {"texto": fragmento})
    for extra in plan.extras:
        yield extra

    total_ms = _ms(entrada.inicio)
    respuesta = "".join(partes)
    await _guardar(db, entrada, enmascarado.texto, plan, respuesta, ttft_ms, total_ms)
    await _guardar_en_cache(servicios, plan, respuesta)
    log.info(  # solo métricas: nunca el texto del cliente ni la respuesta
        "chat_respuesta",
        intencion=plan.intencion,
        confianza=plan.confianza,
        origen=plan.origen,
        modelo=modelo.color,
        ttft_ms=ttft_ms,
        latencia_ms=total_ms,
        fuentes=len(plan.fuentes),
    )
    yield evento(
        "done",
        {
            "latencia_ms": total_ms,
            "ttft_ms": ttft_ms,
            "origen": plan.origen,
            "fuentes": plan.fuentes,
        },
    )


async def atender(entrada: EntradaChat, servicios: Servicios) -> AsyncIterator[Evento]:
    async with SesionLocal() as db:
        async for e in _atender(db, entrada, servicios):
            yield e
