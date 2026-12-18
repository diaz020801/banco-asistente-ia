"""Guarda en un archivo las observaciones abiertas de SonarCloud para el PR o la rama principal.

El plan gratuito solo las muestra a los miembros de la organización; con este reporte quedan como
artefacto de cada ejecución. Solo informa: el Quality Gate lo decide el propio SonarCloud.
Usa SONAR_TOKEN y, en un pull request, PR_NUMERO.
"""

import os
import sys
from pathlib import Path

import httpx

API = "https://sonarcloud.io/api"
PROYECTO = "diaz020801_banco-asistente-ia"
SALIDA = Path("../reportes/sonarcloud.md")


def consultar(ruta: str, lista: str, **filtros: str) -> list[dict]:
    parametros = {"ps": "500"} | filtros
    if numero := os.environ.get("PR_NUMERO"):
        parametros["pullRequest"] = numero
    cabeceras = {"Authorization": f"Bearer {os.environ['SONAR_TOKEN']}"}
    respuesta = httpx.get(f"{API}/{ruta}", params=parametros, headers=cabeceras, timeout=30)
    respuesta.raise_for_status()
    return respuesta.json()[lista]


def fila(tipo: str, gravedad: str, dato: dict) -> str:
    lugar = f"{dato['component'].split(':')[-1]}:{dato.get('line', '-')}"
    regla = dato.get("rule") or dato.get("ruleKey", "")
    return f"| {tipo} | {gravedad} | {regla} | `{lugar}` | {dato['message'].replace('|', '/')} |"


def main() -> None:
    observaciones = consultar("issues/search", "issues", componentKeys=PROYECTO, resolved="false")
    puntos = consultar("hotspots/search", "hotspots", projectKey=PROYECTO, status="TO_REVIEW")
    orden = {"VULNERABILITY": 0, "BUG": 1, "CODE_SMELL": 2}
    observaciones.sort(key=lambda o: (orden.get(o["type"], 3), o["severity"]))
    lineas = ["| Tipo | Gravedad | Regla | Lugar | Mensaje |", "|---|---|---|---|---|"]
    lineas += [fila(o["type"], o["severity"], o) for o in observaciones]
    lineas += [fila("HOTSPOT", p["vulnerabilityProbability"], p) for p in puntos]
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    sys.stdout.write("\n".join(lineas) + "\n")


if __name__ == "__main__":
    main()
