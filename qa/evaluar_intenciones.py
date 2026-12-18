"""RNF-05: acierto del clasificador de intenciones sobre un set etiquetado.

Regla acordada por el equipo (22/10/2026):
    acierto RNF-05 = (correctas + derivadas) / total de consultas CRÍTICAS del set  ≥ 98 %
    - correcta: intención correcta con confianza ≥ 0.80
    - derivada: confianza < 0.80 (pasa a un asesor humano) → cuenta como acierto
    - error:    intención equivocada con confianza ≥ 0.80 → el único error
Controles de honestidad: % de derivación (meta ≤ 5 %) y acierto SIN contar derivaciones.

Cada texto pasa primero por el enmascarado del servidor, igual que en el chat real.

Uso (PowerShell, desde backend/ con el entorno virtual activo):
    python ..\\qa\\evaluar_intenciones.py ..\\qa\\dataset\\consultas_desarrollo.jsonl
    python ..\\qa\\evaluar_intenciones.py ..\\qa\\dataset\\consultas_prueba.jsonl --guardar
"""

import argparse
import asyncio
import json
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))
sys.path.insert(0, str(RAIZ / "qa"))

from conjuntos import conjunto  # noqa: E402

from app.services.ia.clasificador import (  # noqa: E402
    INTENCIONES,
    INTENCIONES_CRITICAS,
    UMBRAL_CONFIANZA,
    clasificar,
)
from app.services.ia.enmascarado import enmascarar  # noqa: E402
from app.services.ia.llm import ClienteOllama, LLMFalso  # noqa: E402

MODO_FALSO = "reglas + LLMFalso (sin modelo real: lo que las reglas no deciden se deriva)"
META_ACIERTO = 98.0
META_DERIVACION = 5.0
DERIVAR = "derivar"


@dataclass(frozen=True)
class Resultado:
    id: str
    texto_enmascarado: str
    esperada: str
    predicha: str  # intención, o "derivar" si la confianza < 0.80
    confianza: float
    fuente: str

    @property
    def tipo(self) -> str:
        if self.predicha == DERIVAR:
            return "derivada"
        return "correcta" if self.predicha == self.esperada else "error"


def cargar(ruta: Path) -> list[dict]:
    filas = [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines() if linea]
    desconocidas = {f["intencion"] for f in filas} - INTENCIONES
    if desconocidas:
        raise SystemExit(f"Intenciones desconocidas en el dataset: {desconocidas}")
    return filas


async def evaluar(filas: list[dict], llm=None) -> list[Resultado]:
    llm = llm or LLMFalso()
    resultados = []
    for fila in filas:
        texto = enmascarar(fila["texto"]).texto
        c = await clasificar(texto, llm)
        predicha = c.intencion if c.confianza >= UMBRAL_CONFIANZA else DERIVAR
        resultados.append(
            Resultado(fila["id"], texto, fila["intencion"], predicha, c.confianza, c.fuente)
        )
    return resultados


def porcentaje(parte: int, total: int) -> float:
    return 100 * parte / total if total else 0.0


def metricas(resultados: list[Resultado]) -> dict:
    criticas = [r for r in resultados if r.esperada in INTENCIONES_CRITICAS]
    tipos = Counter(r.tipo for r in criticas)
    total = len(criticas)
    return {
        "total": len(resultados),
        "criticas": total,
        "correctas": tipos["correcta"],
        "derivadas": tipos["derivada"],
        "errores": tipos["error"],
        "acierto": porcentaje(tipos["correcta"] + tipos["derivada"], total),
        "derivacion": porcentaje(tipos["derivada"], total),
        "acierto_sin_derivar": porcentaje(tipos["correcta"], total),
        "acierto_global": porcentaje(sum(r.tipo != "error" for r in resultados), len(resultados)),
    }


def por_intencion(resultados: list[Resultado]) -> list[tuple[str, float, float, int]]:
    filas = []
    for intencion in sorted(INTENCIONES):
        vp = sum(r.esperada == intencion and r.predicha == intencion for r in resultados)
        predichas = sum(r.predicha == intencion for r in resultados)
        reales = sum(r.esperada == intencion for r in resultados)
        filas.append((intencion, porcentaje(vp, predichas), porcentaje(vp, reales), reales))
    return filas


def matriz(resultados: list[Resultado]) -> list[str]:
    columnas = [*sorted(INTENCIONES), DERIVAR]
    cuenta = Counter((r.esperada, r.predicha) for r in resultados)
    lineas = ["| real \\ predicha | " + " | ".join(columnas) + " |"]
    lineas.append("|---" * (len(columnas) + 1) + "|")
    for real in sorted(INTENCIONES):
        celdas = [str(cuenta[(real, p)] or "·") for p in columnas]
        lineas.append(f"| **{real}** | " + " | ".join(celdas) + " |")
    return lineas


def reporte(nombre: str, resultados: list[Resultado], modo: str = MODO_FALSO) -> str:
    m = metricas(resultados)
    por_llm = sum(r.fuente == "llm" for r in resultados)
    cumple = "✅" if m["acierto"] >= META_ACIERTO else "❌"
    cumple_der = "✅" if m["derivacion"] <= META_DERIVACION else "❌"
    lineas = [
        f"# RNF-05: acierto de intenciones ({nombre})",
        "",
        f"Fecha: {datetime.now():%Y-%m-%d %H:%M} · Modo: {modo} · "
        f"Decididas por el modelo: {por_llm} de {len(resultados)}",
        "",
        *(
            [
                "> ⚠️ **Set de DESARROLLO: no es evidencia de RNF-05.** Las reglas se ajustaron "
                "mirando estas consultas. El 98 % se reporta solo sobre el set de prueba vigente "
                "(`consultas_prueba_v3.jsonl`), medido una sola vez.",
                "",
            ]
            if "desarrollo" in nombre or "_v1" in nombre or "_v2" in nombre
            else []
        ),
        "| Consultas | Críticas | Correctas | Derivadas | Errores | Acierto RNF-05 | % derivación "
        "| Acierto sin derivaciones |",
        "|---|---|---|---|---|---|---|---|",
        f"| {m['total']} | {m['criticas']} | {m['correctas']} | {m['derivadas']} | {m['errores']} "
        f"| **{m['acierto']:.1f} %** {cumple} | {m['derivacion']:.1f} % {cumple_der} "
        f"| {m['acierto_sin_derivar']:.1f} % |",
        "",
        f"Metas: acierto ≥ {META_ACIERTO} % sobre las críticas · derivación ≤ {META_DERIVACION} %. "
        f"Acierto sobre todas las consultas (informativo): {m['acierto_global']:.1f} %.",
        "",
        "## Por intención",
        "",
        "| Intención | Precisión | Recall | Casos |",
        "|---|---|---|---|",
        *(f"| {i} | {p:.1f} % | {r:.1f} % | {n} |" for i, p, r, n in por_intencion(resultados)),
        "",
        "## Matriz de confusión",
        "",
        *matriz(resultados),
        "",
        "## Errores (intención equivocada con confianza ≥ 0.80)",
        "",
    ]
    errores = [r for r in resultados if r.tipo == "error"]
    lineas += [
        f"- {r.id} `{r.texto_enmascarado}` → {r.predicha} ({r.confianza:.2f}), era {r.esperada}"
        for r in errores
    ] or ["Ninguno."]
    return "\n".join(lineas) + "\n"


def incumplimientos(m: dict, minimo_acierto: float, minimo_correctas: int) -> list[str]:
    """Gate del CI. Se exigen las dos cosas porque una derivación cuenta como acierto: sin el
    mínimo de correctas, un clasificador que derivara todo al asesor "acertaría" el 100 %."""
    fallas = []
    if m["acierto"] < minimo_acierto:
        fallas.append(f"acierto {m['acierto']:.1f} % < {minimo_acierto} %")
    if m["correctas"] < minimo_correctas:
        fallas.append(f"correctas {m['correctas']} < {minimo_correctas}")
    return fallas


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dataset", help="nombre del archivo en qa/dataset/")
    parser.add_argument("--guardar", action="store_true", help="guarda en docs/evidencias/")
    parser.add_argument("--llm", choices=["falso", "ollama"], default="falso")
    parser.add_argument("--modelo", default="llama3.1:8b", help="modelo de Ollama")
    parser.add_argument("--minimo-acierto", type=float, default=0.0, help="gate del CI (%%)")
    parser.add_argument("--minimo-correctas", type=int, default=0, help="gate del CI (críticas)")
    argumentos = parser.parse_args()

    dataset = conjunto(argumentos.dataset)
    llm, modo, sufijo = None, MODO_FALSO, ""
    if argumentos.llm == "ollama":
        llm = ClienteOllama("http://localhost:11434", argumentos.modelo)
        modo = f"reglas + {argumentos.modelo} (Ollama, JSON con esquema, temperatura 0)"
        sufijo = "_" + argumentos.modelo.replace(":", "-").replace(".", "")
    resultados = asyncio.run(evaluar(cargar(dataset), llm))
    nombre = dataset.stem + sufijo
    texto = reporte(nombre, resultados, modo)
    sys.stdout.buffer.write(texto.encode("utf-8"))
    if argumentos.guardar:
        destino = RAIZ / "docs" / "evidencias" / f"rnf05_{nombre}_{datetime.now():%Y-%m-%d}.md"
        destino.write_text(texto, encoding="utf-8")
        print(f"\nGuardado en {destino}")  # noqa: T201
    m = metricas(resultados)
    fallas = incumplimientos(m, argumentos.minimo_acierto, argumentos.minimo_correctas)
    print(  # noqa: T201
        f"\nRNF-05: acierto {m['acierto']:.1f} %, {m['correctas']} de {m['criticas']} correctas"
        + (f" | NO CUMPLE EL GATE: {'; '.join(fallas)}" if fallas else "")
    )
    return 1 if fallas else 0


if __name__ == "__main__":
    raise SystemExit(main())
