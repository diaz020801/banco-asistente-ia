"""RAG sobre los documentos oficiales del banco (RNF-05, B2-08/B2-09). Sin LangChain.

- Carga: cada documento de `docs_rag/` se divide por secciones (## …), se calcula el embedding de
  cada fragmento (bge-m3) y se guarda en `fragmento_rag` (pgvector, índice HNSW coseno).
- Búsqueda: los k fragmentos más cercanos a la pregunta (ya enmascarada), si están a menos de la
  distancia máxima. Si ninguno es relevante, el asistente dice que no tiene esa información en
  vez de inventarla.
- La versión de cada documento es el hash de su contenido + el modelo de embeddings: si cambia
  uno de los dos, se recarga. La versión del conjunto entra en la clave de la caché semántica.
"""

import asyncio
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import DocumentoRAG, FragmentoRAG
from app.services.ia.embeddings import ModeloEmbeddings

CARPETA_DOCUMENTOS = Path(__file__).resolve().parents[3] / "docs_rag"
SIN_DOCUMENTOS = "sin-docs"

SISTEMA_RAG = (
    "Eres el asistente del Banco Amazónico (banco emulado, datos de prueba). Responde en español, "
    "en no más de 3 oraciones, usando SOLO la información de los fragmentos oficiales que se te "
    "dan. Copia las cifras tal como aparecen. Si los fragmentos no responden la pregunta, di que "
    "no tienes esa información y sugiere hablar con un asesor. Termina con '(Fuente: <título>)'."
)


@dataclass(frozen=True)
class Fragmento:
    titulo: str
    contenido: str
    distancia: float


@dataclass(frozen=True)
class DocumentoTroceado:
    titulo: str
    fuente: str
    version: str
    fragmentos: list[str]


def trocear(texto: str, fuente: str, embeddings: str) -> DocumentoTroceado:
    """Un fragmento por sección (## …), con el título del documento y de la sección incluidos
    para que el fragmento se entienda solo."""
    titulo = re.search(r"^# (.+)$", texto, re.MULTILINE).group(1).strip()
    secciones = re.split(r"^## ", texto, flags=re.MULTILINE)
    introduccion = secciones[0].split("\n", 1)[1].strip()
    fragmentos = [f"{titulo}. {introduccion}"] if introduccion else []
    for seccion in secciones[1:]:
        encabezado, _, cuerpo = seccion.partition("\n")
        cuerpo = " ".join(cuerpo.split())
        fragmentos.append(f"{titulo} — {encabezado.strip()}: {cuerpo}")
    version = hashlib.sha256(f"{embeddings}\n{texto}".encode()).hexdigest()[:16]
    return DocumentoTroceado(titulo, fuente, version, fragmentos)


async def _cargar_uno(
    db: AsyncSession, embeddings: ModeloEmbeddings, documento: DocumentoTroceado
) -> str:
    existente = await db.scalar(select(DocumentoRAG).where(DocumentoRAG.fuente == documento.fuente))
    if existente and existente.version == documento.version:
        return "sin_cambios"
    if existente:
        await db.execute(
            delete(FragmentoRAG).where(FragmentoRAG.id_documento == existente.id_documento)
        )
        existente.titulo, existente.version = documento.titulo, documento.version
        fila, estado = existente, "actualizado"
    else:
        fila = DocumentoRAG(
            titulo=documento.titulo, fuente=documento.fuente, version=documento.version
        )
        db.add(fila)
        estado = "nuevo"
    await db.flush()
    for contenido in documento.fragmentos:
        vector = await embeddings.embeber(contenido)
        db.add(FragmentoRAG(id_documento=fila.id_documento, contenido=contenido, embedding=vector))
    return estado


def _leer(carpeta: Path) -> list[tuple[str, str]]:
    return [(a.name, a.read_text(encoding="utf-8")) for a in sorted(carpeta.glob("*.md"))]


async def cargar_documentos(
    db: AsyncSession, embeddings: ModeloEmbeddings, carpeta: Path = CARPETA_DOCUMENTOS
) -> dict[str, str]:
    """Idempotente: solo recalcula lo que cambió.

    Devuelve {fuente: "nuevo" | "actualizado" | "sin_cambios"}."""
    resultado = {}
    for nombre, texto in await asyncio.to_thread(_leer, carpeta):
        documento = trocear(texto, nombre, embeddings.nombre)
        resultado[nombre] = await _cargar_uno(db, embeddings, documento)
    await db.commit()
    return resultado


async def buscar(db: AsyncSession, vector: list[float], k: int | None = None) -> list[Fragmento]:
    ajustes = get_settings()
    distancia = FragmentoRAG.embedding.cosine_distance(vector)
    filas = await db.execute(
        select(DocumentoRAG.titulo, FragmentoRAG.contenido, distancia.label("distancia"))
        .join(DocumentoRAG, DocumentoRAG.id_documento == FragmentoRAG.id_documento)
        .where(DocumentoRAG.is_active.is_(True), FragmentoRAG.is_active.is_(True))
        .order_by(distancia)
        .limit(k or ajustes.rag_k)
    )
    return [
        Fragmento(titulo, contenido, float(d))
        for titulo, contenido, d in filas
        if d <= ajustes.rag_distancia_maxima
    ]


async def version_documentos(db: AsyncSession) -> str:
    versiones = await db.scalars(
        select(DocumentoRAG.version)
        .where(DocumentoRAG.is_active.is_(True))
        .order_by(DocumentoRAG.fuente)
    )
    unidas = ",".join(versiones)
    return hashlib.sha256(unidas.encode()).hexdigest()[:8] if unidas else SIN_DOCUMENTOS


def mensaje_con_contexto(pregunta: str, fragmentos: list[Fragmento]) -> str:
    contexto = "\n".join(f"[{f.titulo}] {f.contenido}" for f in fragmentos)
    return f"Fragmentos oficiales:\n{contexto}\n\nPregunta del cliente: {pregunta}"


def fuentes(fragmentos: list[Fragmento]) -> list[str]:
    return list(dict.fromkeys(f.titulo for f in fragmentos))
