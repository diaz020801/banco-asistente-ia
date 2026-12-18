"""Tabla factor → herramienta → umbral → resultado para $GITHUB_STEP_SUMMARY.

    python qa/ci/resumen.py <carpeta con los .jsonl> [job=resultado ...]

Cada `job=resultado` viene de `needs.<job>.result`. Termina en 1 si algún job no fue exitoso: es la
puerta final de la calidad.
"""

import json
import sys
from pathlib import Path

ICONOS = {"cumple": "✅ Cumple", "falla": "❌ No cumple", "omitido": "⚠️ Omitido"}
ORDEN = ["Seguridad", "Mantenibilidad", "Adecuación funcional"]


def leer(carpeta: Path) -> list[dict]:
    filas = [
        json.loads(linea)
        for archivo in sorted(carpeta.rglob("*.jsonl"))
        for linea in archivo.read_text(encoding="utf-8").splitlines()
        if linea
    ]
    return sorted(filas, key=lambda f: ORDEN.index(f["factor"]))


def celda(texto: str) -> str:
    return texto.replace("|", "\\|").replace("\n", " ")


def tabla(filas: list[dict]) -> list[str]:
    lineas = ["| Factor ISO/IEC 25010 | Herramienta | Umbral | Resultado | Estado |"]
    lineas.append("|---|---|---|---|---|")
    for f in filas:
        datos = [celda(f[c]) for c in ("factor", "herramienta", "umbral", "resultado")]
        lineas.append(f"| {' | '.join(datos)} | {ICONOS[f['estado']]} |")
    return lineas


def main(argv: list[str]) -> int:
    filas = leer(Path(argv[0]))
    jobs = dict(a.rsplit("=", 1) for a in argv[1:])
    aprobado = bool(filas) and all(r == "success" for r in jobs.values())
    veredicto = "✅ Puerta de calidad aprobada" if aprobado else "❌ Puerta de calidad no aprobada"
    lineas = [f"# {veredicto}", "", *tabla(filas), "", "| Job | Resultado |", "|---|---|"]
    lineas += [f"| {j} | {'✅' if r == 'success' else '❌'} {r} |" for j, r in jobs.items()]
    sys.stdout.buffer.write(("\n".join(lineas) + "\n").encode("utf-8"))
    return 0 if aprobado else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
