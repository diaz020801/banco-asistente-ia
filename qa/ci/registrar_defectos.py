"""Registro de defectos: un issue por factor cuando el pipeline falla en main.

Lee los jobs de la ejecución, agrupa los que fallaron por factor y abre un issue con la etiqueta
`factor:*`. Si ya hay uno abierto para ese factor, agrega un comentario en lugar de duplicarlo.
Usa la CLI `gh` (GH_TOKEN con actions: read e issues: write).

    python qa/ci/registrar_defectos.py <id de la ejecución>
"""

import json
import os
import subprocess
import sys

# Nombre del job en calidad.yml o cd.yml → etiqueta. El primero que coincide gana.
FACTORES = {
    "Seguridad": "factor:seguridad",
    "Mantenibilidad": "factor:mantenibilidad",
    "Adecuación funcional": "factor:adecuacion-funcional",
    "APK": "entrega-continua",
    "Imagen": "entrega-continua",
}
COLORES = {
    "defecto": "d73a4a",
    "factor:seguridad": "b60205",
    "factor:mantenibilidad": "1d76db",
    "factor:adecuacion-funcional": "0e8a16",
    "entrega-continua": "5319e7",
}
REPO = os.environ.get("GITHUB_REPOSITORY", "{owner}/{repo}")


def gh(*argumentos: str) -> str:
    return subprocess.run(  # noqa: S603 - argumentos propios, sin shell
        ["gh", *argumentos],  # noqa: S607
        check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout  # fmt: skip


def agrupar(jobs: list[dict]) -> dict[str, list[dict]]:
    """Jobs fallidos por etiqueta. "Puerta de calidad" no cuenta: solo repite a los demás."""
    grupos: dict[str, list[dict]] = {}
    for job in jobs:
        if job["conclusion"] not in ("failure", "timed_out"):
            continue
        nombre = job["name"].removeprefix("Calidad / ")
        etiqueta = next((e for f, e in FACTORES.items() if nombre.startswith(f)), None)
        if etiqueta:
            grupos.setdefault(etiqueta, []).append(job | {"name": nombre})
    return grupos


def cuerpo(jobs: list[dict], ejecucion: dict) -> str:
    lineas = [
        f"El pipeline falló en `{ejecucion['head_branch']}` con el commit "
        f"`{ejecucion['head_sha'][:7]}`.",
        "",
        f"**Ejecución:** {ejecucion['html_url']}",
        "",
        "| Job | Paso que falló |",
        "|---|---|",
    ]
    for job in jobs:
        pasos = [p["name"] for p in job.get("steps", []) if p["conclusion"] == "failure"]
        lineas.append(f"| [{job['name']}]({job['html_url']}) | {', '.join(pasos) or 'sin dato'} |")
    return "\n".join([*lineas, "", "_Registrado automáticamente por el pipeline._"])


def registrar(etiqueta: str, texto: str) -> None:
    for nombre in ("defecto", etiqueta):
        gh("label", "create", nombre, "--color", COLORES[nombre], "--force")
    abiertos = json.loads(
        gh("issue", "list", "--state", "open", "--label", f"defecto,{etiqueta}", "--json", "number")
    )
    if abiertos:
        sys.stdout.write(gh("issue", "comment", str(abiertos[0]["number"]), "--body", texto))
        return
    titulo = f"[Pipeline] Falla en main: {etiqueta.removeprefix('factor:')}"
    sys.stdout.write(
        gh("issue", "create", "--title", titulo, "--body", texto, "--label", f"defecto,{etiqueta}")
    )


def main(id_ejecucion: str) -> None:
    base = f"repos/{REPO}/actions/runs/{id_ejecucion}"
    ejecucion = json.loads(gh("api", base))
    jobs = json.loads(gh("api", f"{base}/jobs?per_page=100"))["jobs"]
    for etiqueta, fallidos in agrupar(jobs).items():
        registrar(etiqueta, cuerpo(fallidos, ejecucion))


if __name__ == "__main__":
    main(sys.argv[1])
