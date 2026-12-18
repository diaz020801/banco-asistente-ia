"""Lista las consultas de los sets de DESARROLLO en que las reglas no aciertan (para estudiar).

Nunca se corre sobre el set de prueba vigente: mirar sus fallas lo quemaría (qa/dataset/README.md).

Uso (desde backend/ con el entorno virtual activo):
    python ..\\qa\\analizar_fallas.py ..\\qa\\dataset\\consultas_desarrollo.jsonl
        ..\\qa\\dataset\\consultas_prueba_v1.jsonl [--solo-resumen]
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "backend"))
sys.path.insert(0, str(RAIZ / "qa"))

from conjuntos import conjunto  # noqa: E402

from app.services.ia.clasificador import (  # noqa: E402
    INTENCIONES_CRITICAS,
    UMBRAL_CONFIANZA,
    por_reglas,
)
from app.services.ia.enmascarado import enmascarar  # noqa: E402

PROHIBIDO = "consultas_prueba_v3"  # el set de prueba vigente: nunca se analiza


def analizar(rutas: list[Path]) -> tuple[Counter, list[str]]:
    resumen: Counter = Counter()
    fallas = []
    for ruta in rutas:
        if PROHIBIDO in ruta.name:
            raise SystemExit("El set de prueba vigente no se analiza: se mide una sola vez.")
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            if not linea.strip():
                continue
            fila = json.loads(linea)
            texto = enmascarar(fila["texto"]).texto
            c = por_reglas(texto)
            esperada = fila["intencion"]
            if c is None or c.confianza < UMBRAL_CONFIANZA:
                tipo = "sin decidir"
                predicha = "—" if c is None else f"{c.intencion}?"
            elif c.intencion == esperada:
                resumen[(esperada, "ok")] += 1
                continue
            else:
                tipo, predicha = "ERROR", c.intencion
            critica = "C" if esperada in INTENCIONES_CRITICAS else " "
            resumen[(esperada, tipo)] += 1
            fallas.append(
                f"{critica} {tipo:<11} {esperada:<22} → {predicha:<22} {fila['id']}: {texto}"
            )
    return resumen, fallas


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sets", nargs="+")
    parser.add_argument("--solo-resumen", action="store_true")
    argumentos = parser.parse_args()
    resumen, fallas = analizar([conjunto(s) for s in argumentos.sets])
    salida = [] if argumentos.solo_resumen else sorted(fallas, key=lambda f: f[2:40])
    criticas = {k: v for k, v in resumen.items() if k[0] in INTENCIONES_CRITICAS}
    total = sum(criticas.values())
    ok = sum(v for k, v in criticas.items() if k[1] == "ok")
    errores = sum(v for k, v in criticas.items() if k[1] == "ERROR")
    salida.append(
        f"Críticas: {total} · decididas bien por reglas: {ok} ({100 * ok / total:.1f} %) · "
        f"errores: {errores} · sin decidir: {total - ok - errores}"
    )
    no_criticas = {k: v for k, v in resumen.items() if k[0] not in INTENCIONES_CRITICAS}
    salida.append(f"No críticas: {dict(sorted(no_criticas.items()))}")
    sys.stdout.buffer.write(("\n".join(salida) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
