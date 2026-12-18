"""Lee los reportes JSON de OWASP ZAP y falla si hay alertas de riesgo alto.

ZAP no usa el nivel "crítico": su máximo es "alto" (riskcode 3). Las medias y bajas se informan,
pero no bloquean (umbral del encargo: 0 hallazgos altos o críticos).

Se ejecuta desde la raíz del repositorio y lee todos los .json de reportes/zap/.
"""

import json
import sys
from pathlib import Path

ALTO = 3
CARPETA = Path("reportes/zap")
NIVELES = {3: "altas", 2: "medias", 1: "bajas", 0: "informativas"}


def alertas(rutas: list[Path]) -> dict[str, dict]:
    """Alertas únicas por identificador entre todos los reportes."""
    unicas = {}
    for ruta in rutas:
        sitios = json.loads(ruta.read_text(encoding="utf-8"))["site"]
        if not sitios:
            raise SystemExit(f"{ruta}: ZAP no llegó a analizar ningún sitio")
        for sitio in sitios:
            for alerta in sitio["alerts"]:
                unicas[alerta["alertRef"]] = alerta
    return unicas


def main() -> int:
    reportes = sorted(CARPETA.glob("*.json"))
    if not reportes:
        raise SystemExit(f"No hay reportes de ZAP en {CARPETA}")
    halladas = alertas(reportes).values()
    for a in sorted(halladas, key=lambda a: -int(a["riskcode"])):
        sys.stdout.write(f"- [{a['riskdesc']}] {a['name']} ({a['count']} casos)\n")
    cuenta = {n: sum(int(a["riskcode"]) == n for a in halladas) for n in NIVELES}
    sys.stdout.write("ZAP: " + ", ".join(f"{cuenta[n]} {NIVELES[n]}" for n in NIVELES) + "\n")
    return 1 if cuenta[ALTO] else 0


if __name__ == "__main__":
    raise SystemExit(main())
